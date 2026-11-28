from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import InvalidTokenException, TokenExpiredException
from src.core.logging_conf import correlation_id_ctx
from src.core.rate_limit import client_address, limit_requests
from src.dependencies.auth import get_current_user
from src.dependencies.database import get_db_session
from src.models.user import User
from src.schemas.response import APIResponse
from src.schemas.user import (
    TokenResponse,
    UserLoginRequest,
    UserResponse,
    UserSignUpRequest,
)
from src.services.auth import AuthService


router = APIRouter(prefix="/auth", tags=["Authentication"])


def set_session_cookies(response: Response, access: str, refresh: str) -> None:
    for key, value, max_age in (
        ("access_token", access, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60),
        ("refresh_token", refresh, settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400),
    ):
        response.set_cookie(
            key,
            value,
            max_age=max_age,
            httponly=True,
            secure=settings.APP_ENV == "public",
            samesite="lax",
        )


def clear_session_cookies(response: Response) -> None:
    for key in ("access_token", "refresh_token"):
        response.delete_cookie(key, httponly=True, secure=settings.APP_ENV == "public")


def invalid_session(exc: InvalidTokenException | TokenExpiredException) -> Response:
    response = JSONResponse(
        status_code=401,
        content={
            "success": False,
            "data": None,
            "error": {"code": exc.code, "message": exc.message},
            "correlation_id": correlation_id_ctx.get(),
        },
    )
    clear_session_cookies(response)
    return response


@router.post(
    "/signup",
    response_model=APIResponse[UserResponse],
    status_code=201,
    dependencies=[Depends(limit_requests("signup", 5))],
)
async def signup(
    payload: UserSignUpRequest,
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[UserResponse]:
    """Register a new user profile with credentials validation."""
    auth_service = AuthService(db)
    user = await auth_service.register_user(
        username=payload.username, password=payload.password
    )

    # Map to schema response
    user_data = UserResponse.model_validate(user)

    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.post(
    "/login",
    response_model=APIResponse[UserResponse],
    dependencies=[Depends(limit_requests("login", 10))],
)
async def login(
    request: Request,
    response: Response,
    payload: UserLoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[UserResponse]:
    """Authenticate credentials and issue session tokens via HttpOnly cookies."""
    auth_service = AuthService(db)
    client_ip = client_address(request)
    user_agent = request.headers.get("user-agent", "unknown")

    access_token, refresh_token, user = await auth_service.login_user(
        username=payload.username,
        password=payload.password,
        ip_address=client_ip,
        user_agent=user_agent,
    )

    set_session_cookies(response, access_token, refresh_token)

    user_data = UserResponse.model_validate(user)

    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.post(
    "/refresh",
    response_model=APIResponse[TokenResponse],
    dependencies=[Depends(limit_requests("refresh", 30))],
)
async def refresh(
    request: Request, response: Response, db: AsyncSession = Depends(get_db_session)
) -> APIResponse[TokenResponse] | Response:
    """Rotate JWT session tokens using the HttpOnly refresh cookie."""
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        return invalid_session(InvalidTokenException("Refresh token missing"))

    auth_service = AuthService(db)
    client_ip = client_address(request)
    user_agent = request.headers.get("user-agent", "unknown")

    try:
        new_access_token, new_refresh_token = await auth_service.refresh_session(
            refresh_token=refresh_token, ip_address=client_ip, user_agent=user_agent
        )
    except (InvalidTokenException, TokenExpiredException) as exc:
        return invalid_session(exc)

    set_session_cookies(response, new_access_token, new_refresh_token)

    return APIResponse(
        success=True,
        data=TokenResponse(message="Tokens rotated successfully"),
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.post("/logout", response_model=APIResponse[TokenResponse])
async def logout(
    request: Request, response: Response, db: AsyncSession = Depends(get_db_session)
) -> APIResponse[TokenResponse]:
    """Revoke the database refresh token and clear user session cookies."""
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        auth_service = AuthService(db)
        await auth_service.logout_user(refresh_token)

    clear_session_cookies(response)

    return APIResponse(
        success=True,
        data=TokenResponse(message="Logged out successfully"),
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.get("/me", response_model=APIResponse[UserResponse])
async def get_me(
    current_user: User = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    """Retrieve profile data for the authenticated user session."""
    user_data = UserResponse.model_validate(current_user)
    return APIResponse(
        success=True,
        data=user_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )
