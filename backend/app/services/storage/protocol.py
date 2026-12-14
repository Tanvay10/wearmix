from pathlib import Path
from typing import Protocol
from uuid import UUID


class StorageProvider(Protocol):
    name: str

    def save_bytes(
        self,
        data: bytes,
        *,
        user_id: UUID | str,
        asset_type: str,
        filename: str,
        local_reference: str | None = None,
        public_id: str | None = None,
    ) -> str: ...

    def read_bytes(self, reference: str) -> bytes: ...

    def delete(self, reference: str) -> bool: ...

    def exists(self, reference: str) -> bool: ...

    def get_reference(self, reference: str) -> str: ...

    def local_path(self, reference: str) -> Path: ...

