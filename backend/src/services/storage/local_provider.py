import asyncio
import os
import uuid

from src.core.config import settings
from src.core.exceptions import StorageException
from src.services.storage.base import StorageProvider


class LocalStorageProvider(StorageProvider):
    """Storage provider saving files to the local file system."""

    def __init__(self, base_dir: str = settings.UPLOAD_DIR):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def _path(self, key: str) -> str:
        root = os.path.realpath(self.base_dir)
        if not key or "/" in key or "\\" in key or key in {".", ".."}:
            raise ValueError("Invalid storage key")
        path = os.path.realpath(os.path.join(root, key))
        if os.path.dirname(path) != root:
            raise ValueError("Invalid storage key")
        return path

    def _save_file_sync(self, file_name: str, contents: bytes) -> str:
        with open(self._path(file_name), "wb") as file:
            file.write(contents)
        return file_name

    def _get_file_sync(self, file_path: str) -> bytes:
        with open(self._path(file_path), "rb") as file:
            return file.read()

    def _delete_file_sync(self, file_path: str) -> None:
        path = self._path(file_path)
        if os.path.exists(path):
            os.remove(path)

    async def save_file(self, file_name: str, contents: bytes) -> str:
        """Asynchronously save file to the local directory."""
        try:
            return await asyncio.to_thread(self._save_file_sync, file_name, contents)
        except Exception as e:
            raise StorageException("Failed to save attachment.") from e

    async def get_file(self, file_path: str) -> bytes:
        """Asynchronously retrieve local file contents."""
        try:
            return await asyncio.to_thread(self._get_file_sync, file_path)
        except Exception as e:
            raise StorageException("Failed to read attachment.") from e

    async def delete_file(self, file_path: str) -> None:
        """Asynchronously delete local file."""
        try:
            await asyncio.to_thread(self._delete_file_sync, file_path)
        except Exception as e:
            raise StorageException("Failed to delete attachment.") from e

    async def check_health(self) -> bool:
        """Check if local storage directory is writable."""
        try:
            test_file = os.path.join(self.base_dir, f".health_{uuid.uuid4()}")

            def test_write_and_delete() -> None:
                with open(test_file, "w") as f:
                    f.write("health_check")
                os.remove(test_file)

            await asyncio.to_thread(test_write_and_delete)
            return True
        except Exception:
            return False
