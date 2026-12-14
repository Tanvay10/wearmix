import uuid
from pathlib import Path
from uuid import UUID


class LocalStorageProvider:
    name = "local"

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, reference: str) -> Path:
        candidate = Path(reference)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError("Image reference is outside the local storage root")
        return resolved

    def save_bytes(
        self,
        data: bytes,
        *,
        user_id: UUID | str,
        asset_type: str,
        filename: str,
        local_reference: str | None = None,
        public_id: str | None = None,
    ) -> str:
        del asset_type, public_id
        if local_reference:
            reference = local_reference
        else:
            safe_name = Path(filename).name
            reference = f"{user_id}/{uuid.uuid4().hex}_{safe_name}"
        path = self._safe_path(reference)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path.relative_to(self.root).as_posix()

    def read_bytes(self, reference: str) -> bytes:
        return self._safe_path(reference).read_bytes()

    def delete(self, reference: str) -> bool:
        path = self._safe_path(reference)
        if not path.is_file():
            return False
        path.unlink()
        return True

    def exists(self, reference: str) -> bool:
        return self._safe_path(reference).is_file()

    def get_reference(self, reference: str) -> str:
        path = self._safe_path(reference)
        return path.relative_to(self.root).as_posix()

    def local_path(self, reference: str) -> Path:
        return self._safe_path(reference)
