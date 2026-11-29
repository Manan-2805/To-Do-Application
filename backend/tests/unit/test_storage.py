from pathlib import Path
from unittest.mock import patch

import pytest

from src.core.exceptions import StorageException
from src.services.storage.local_provider import LocalStorageProvider


@pytest.mark.asyncio
async def test_local_storage_provider_lifecycle(tmp_path: Path):
    """Test LocalStorageProvider standard CRUD operation flow and health checks."""
    provider = LocalStorageProvider(base_dir=str(tmp_path))

    # Save
    file_path = await provider.save_file("test.txt", b"hello world")
    assert (tmp_path / file_path).exists()

    # Get
    content = await provider.get_file(file_path)
    assert content == b"hello world"

    # Get non-existent
    with pytest.raises(StorageException):
        await provider.get_file("non_existent_file.txt")

    # Check health
    health_ok = await provider.check_health()
    assert health_ok is True

    # Delete
    await provider.delete_file(file_path)
    assert not (tmp_path / file_path).exists()


@pytest.mark.asyncio
async def test_local_storage_provider_exceptions(tmp_path: Path):
    """Test LocalStorageProvider correct wrapping of filesystem exceptions."""
    provider = LocalStorageProvider(base_dir=str(tmp_path))

    # Save exception
    with (
        patch(
            "src.services.storage.local_provider.LocalStorageProvider._save_file_sync",
            side_effect=Exception("Disk full"),
        ),
        pytest.raises(StorageException),
    ):
        await provider.save_file("test.txt", b"content")

    # Delete exception
    with (
        patch(
            "src.services.storage.local_provider.LocalStorageProvider._delete_file_sync",
            side_effect=Exception("Permission denied"),
        ),
        pytest.raises(StorageException),
    ):
        await provider.delete_file("some_path")

    # Check health failure
    with patch("os.path.join", side_effect=Exception("Fatal Error")):
        health_ok = await provider.check_health()
        assert health_ok is False
