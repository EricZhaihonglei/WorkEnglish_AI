"""存储抽象：本地目录（默认）与 S3 兼容对象存储。业务代码禁止直接访问文件系统。"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional, Protocol

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class StorageService(Protocol):
    backend: str

    def save(self, key: str, data: bytes) -> None: ...
    def open(self, key: str) -> bytes: ...
    def delete(self, key: str) -> bool: ...
    def exists(self, key: str) -> bool: ...


class LocalStorageService:
    backend = "local"

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not str(p).startswith(str(self.root)):
            raise AppError("STORAGE_PATH_INVALID", "存储路径非法。", 400)
        return p

    def save(self, key: str, data: bytes) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def open(self, key: str) -> bytes:
        p = self._path(key)
        if not p.is_file():
            raise FileNotFoundError(key)
        return p.read_bytes()

    def delete(self, key: str) -> bool:
        p = self._path(key)
        if p.is_file():
            p.unlink()
            return True
        return False

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()


class S3StorageService:
    backend = "s3"

    def __init__(self) -> None:
        settings = get_settings()
        import boto3  # 延迟导入：仅 s3 后端需要

        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )

    def save(self, key: str, data: bytes) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)

    def open(self, key: str) -> bytes:
        resp = self.client.get_object(Bucket=self.bucket, Key=key)
        return resp["Body"].read()

    def delete(self, key: str) -> bool:
        self.client.delete_object(Bucket=self.bucket, Key=key)
        return True

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False


_storage: Optional[StorageService] = None


def get_storage() -> StorageService:
    global _storage
    if _storage is None:
        settings = get_settings()
        if settings.storage_backend == "s3":
            _storage = S3StorageService()
        else:
            _storage = LocalStorageService(Path(settings.storage_local_dir))
        logger.info("存储后端: %s", _storage.backend)
    return _storage


def generate_object_key(user_id: uuid.UUID, document_id: uuid.UUID, extension: str) -> str:
    """随机对象 Key：不使用用户上传文件名拼路径。"""
    ext = extension if extension.startswith(".") else f".{extension}"
    return f"docs/{user_id}/{document_id}{ext}"
