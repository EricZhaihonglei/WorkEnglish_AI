"""文档与分段 Schema。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_extension: str
    file_size_bytes: int
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    page_count: Optional[int] = None
    extracted_char_count: Optional[int] = None
    parser_version: Optional[str] = None
    processed_at: Optional[datetime] = None
    created_at: datetime


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chunk_index: int
    content: str
    source_type: str
    source_locator: dict
    heading_path: list


class ChunkListOut(BaseModel):
    items: list[ChunkOut]
    total: int
    page: int
    page_size: int


class PreviewOut(BaseModel):
    document_id: uuid.UUID
    page_count: Optional[int] = None
    extracted_char_count: Optional[int] = None
    warning: Optional[str] = None
    chunks_preview: list[ChunkOut]


class DocumentStatusOut(BaseModel):
    document_id: uuid.UUID
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    job_id: Optional[uuid.UUID] = None
    progress: int = 0
