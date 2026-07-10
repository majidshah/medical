"""File storage abstraction.

MVP: local filesystem. The interface (save/load/delete) is designed so swapping
to S3/GCS/R2 later requires only a new implementation class and a config change,
with no call-site modifications.
"""

import asyncio
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import settings

ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg", "application/pdf"}


class StorageBackend(ABC):
    @abstractmethod
    async def save(self, data: bytes, content_type: str) -> str: ...

    @abstractmethod
    async def load(self, key: str) -> bytes: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str | None = None):
        self._base = Path(base_dir or settings.upload_dir)
        self._base.mkdir(parents=True, exist_ok=True)

    async def save(self, data: bytes, content_type: str) -> str:
        ext = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "application/pdf": ".pdf",
        }.get(content_type, "")
        key = f"{uuid.uuid4()}{ext}"
        (self._base / key).write_bytes(data)
        return key

    async def load(self, key: str) -> bytes:
        path = self._base / key
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(key)
        return path.read_bytes()

    async def delete(self, key: str) -> None:
        path = self._base / key
        if path.exists():
            path.unlink()


class S3StorageBackend(StorageBackend):
    """S3-compatible object storage, including Supabase Storage."""

    def __init__(self) -> None:
        import boto3

        required = {
            "S3_ENDPOINT_URL": settings.s3_endpoint_url,
            "S3_REGION": settings.s3_region,
            "S3_BUCKET": settings.s3_bucket,
            "S3_ACCESS_KEY_ID": settings.s3_access_key_id,
            "S3_SECRET_ACCESS_KEY": settings.s3_secret_access_key,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(f"Missing S3 storage configuration: {', '.join(missing)}")

        self._bucket = settings.s3_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
        )

    async def save(self, data: bytes, content_type: str) -> str:
        ext = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "application/pdf": ".pdf",
        }.get(content_type, "")
        key = f"uploads/{uuid.uuid4()}{ext}"
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return key

    async def load(self, key: str) -> bytes:
        try:
            response = await asyncio.to_thread(
                self._client.get_object, Bucket=self._bucket, Key=key
            )
        except self._client.exceptions.NoSuchKey as exc:
            raise FileNotFoundError(key) from exc
        return await asyncio.to_thread(response["Body"].read)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)


_backend: StorageBackend | None = None


def get_storage_backend() -> StorageBackend:
    global _backend
    if _backend is None:
        if settings.storage_backend.lower() == "local":
            _backend = LocalStorageBackend()
        elif settings.storage_backend.lower() == "s3":
            _backend = S3StorageBackend()
        else:
            raise RuntimeError(
                f"Unsupported STORAGE_BACKEND '{settings.storage_backend}'; use 'local' or 's3'"
            )
    return _backend


def set_storage_backend(backend: StorageBackend) -> None:
    global _backend
    _backend = backend
