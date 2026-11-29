import datetime
import hashlib
import uuid

import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import (
    DuplicateEntityException,
    InvalidCredentialsException,
    InvalidTokenException,
    RefreshOverlapException,
    TokenExpiredException,
)
from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password_async,
    verify_password_async,
)
from src.models.refresh_token import RefreshFamily, RefreshToken
from src.models.user import User
from src.repositories.refresh_token import RefreshTokenRepository
from src.repositories.user import UserRepository
from src.services.audit import AuditService


class AuthService:
    """Service layer managing user lifecycle, session creation, rotation and revocation."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.token_repo = RefreshTokenRepository(session)
        self.audit_service = AuditService(session)

    def _hash_token(self, token: str) -> str:
        """Hash token using SHA256 for secure database storage and indexing."""
        return hashlib.sha256(token.encode()).hexdigest()

    async def register_user(self, username: str, password: str) -> User:
        """Register a new user, hashing their password with Argon2id."""
        # Check duplicate
        existing = await self.user_repo.get_by_username(username)
        if existing:
            raise DuplicateEntityException(f"Username '{username}' is already taken.")

        hashed = await hash_password_async(password)
        new_user = User(username=username, hashed_password=hashed)

        try:
            await self.user_repo.create(new_user)
        except IntegrityError as exc:
            await self.session.rollback()
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise DuplicateEntityException("Username is already taken.") from exc
            raise

        await self.audit_service.log_action(
            user_id=new_user.id,
            action="signup",
            entity_type="user",
            entity_id=str(new_user.id),
            metadata={"username": username},
        )
        await self.session.commit()
        return new_user

    async def login_user(
        self, username: str, password: str, ip_address: str, user_agent: str
    ) -> tuple[str, str, User]:
        """Authenticate user, create access/refresh JWT tokens, and store session."""
        user = await self.user_repo.get_by_username(username)
        if not user or not await verify_password_async(password, user.hashed_password):
            raise InvalidCredentialsException()

        access, refresh = await self.start_session(user, ip_address, user_agent)
        return access, refresh, user

    async def start_session(
        self, user: User, ip_address: str, user_agent: str
    ) -> tuple[str, str]:
        """Create a session for an authenticated or newly registered user."""
        # Generate tokens
        access_token = create_access_token(subject=str(user.id))
        refresh_token = create_refresh_token(subject=str(user.id))

        # Hash and store refresh token
        token_hash = self._hash_token(refresh_token)
        expires_at = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        family = RefreshFamily(user_id=user.id, expires_at=expires_at)
        self.session.add(family)
        await self.session.flush()
        rt_entity = RefreshToken(
            user_id=user.id,
            family_id=family.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        await self.token_repo.create(rt_entity)

        # Log Audit
        await self.audit_service.log_action(
            user_id=user.id,
            action="login",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await self.session.commit()
        return access_token, refresh_token

    async def _lock_session(self, token: str) -> tuple[RefreshFamily, RefreshToken]:
        try:
            payload = decode_token(token, settings.JWT_REFRESH_SECRET)
            user_id = uuid.UUID(payload["sub"])
            if payload["type"] != "refresh":
                raise InvalidTokenException()
        except jwt.ExpiredSignatureError as exc:
            raise TokenExpiredException("Refresh token expired") from exc
        except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
            raise InvalidTokenException() from exc

        stored = await self.token_repo.get_by_hash(self._hash_token(token))
        if stored is None or stored.family_id is None or stored.user_id != user_id:
            raise InvalidTokenException()

        family = await self.token_repo.lock_family(stored.family_id)
        if family is None or family.user_id != user_id or family.revoked_at is not None:
            raise InvalidTokenException()
        await self.session.refresh(stored)
        if family.expires_at <= datetime.datetime.now(datetime.UTC):
            raise TokenExpiredException("Refresh session expired")
        return family, stored

    async def refresh_session(
        self, refresh_token: str, ip_address: str, user_agent: str
    ) -> tuple[str, str]:
        received_at = datetime.datetime.now(datetime.UTC)
        family, stored = await self._lock_session(refresh_token)
        now = datetime.datetime.now(datetime.UTC)
        if stored.revoked_at is not None:
            if received_at <= stored.revoked_at + datetime.timedelta(seconds=5):
                await self.session.rollback()
                raise RefreshOverlapException()
            family.revoked_at = now
            await self.audit_service.log_action(
                user_id=family.user_id,
                action="refresh_reuse",
                entity_type="session",
                entity_id=str(family.id),
            )
            await self.session.commit()
            raise InvalidTokenException("Session revoked after refresh token reuse")

        stored.revoked_at = now
        subject = str(family.user_id)
        new_access = create_access_token(subject)
        new_refresh = create_refresh_token(subject, family.expires_at - now)
        await self.token_repo.create(
            RefreshToken(
                user_id=family.user_id,
                family_id=family.id,
                predecessor_id=stored.id,
                token_hash=self._hash_token(new_refresh),
                expires_at=family.expires_at,
            )
        )
        await self.audit_service.log_action(
            user_id=family.user_id,
            action="refresh",
            entity_type="session",
            entity_id=str(family.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.session.commit()
        return new_access, new_refresh

    async def logout_user(self, refresh_token: str) -> None:
        try:
            family, _ = await self._lock_session(refresh_token)
        except (InvalidTokenException, TokenExpiredException):
            await self.session.rollback()
            return
        family.revoked_at = datetime.datetime.now(datetime.UTC)
        await self.audit_service.log_action(
            user_id=family.user_id,
            action="logout",
            entity_type="session",
            entity_id=str(family.id),
        )
        await self.session.commit()
