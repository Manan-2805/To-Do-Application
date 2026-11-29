import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.refresh_token import RefreshFamily, RefreshToken
from src.repositories.base import BaseRepository


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    """Repository managing RefreshToken db access."""

    def __init__(self, session: AsyncSession):
        super().__init__(RefreshToken, session)

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Fetch token metadata using its hash."""
        query = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def lock_family(self, family_id: uuid.UUID) -> RefreshFamily | None:
        result = await self.session.execute(
            select(RefreshFamily).where(RefreshFamily.id == family_id).with_for_update()
        )
        return result.scalar_one_or_none()
