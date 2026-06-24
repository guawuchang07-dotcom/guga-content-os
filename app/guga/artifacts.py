"""Filesystem artifact storage for Guga content tasks."""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings


SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_.-]+")


@dataclass(frozen=True)
class StoredArtifact:
    ref: str
    path: Path
    kind: str
    version: int
    mime_type: str
    metadata: dict[str, Any]

    def to_state_ref(self) -> dict[str, Any]:
        return {
            "ref": self.ref,
            "path": str(self.path),
            "kind": self.kind,
            "version": self.version,
            "mime_type": self.mime_type,
            "metadata": self.metadata,
        }


class GugaArtifactStore:
    """Stores task artifacts on disk and returns lightweight refs for state."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or settings.guga_artifact_root)

    def task_dir(self, task_id: str) -> Path:
        safe_task_id = self._safe_name(task_id or str(uuid.uuid4()))
        return self.root / safe_task_id

    def write_json(
        self,
        *,
        task_id: str,
        kind: str,
        data: Any,
        version: int = 1,
        metadata: dict[str, Any] | None = None,
    ) -> StoredArtifact:
        return self._write(
            task_id=task_id,
            kind=kind,
            content=json.dumps(data, ensure_ascii=False, indent=2),
            suffix=".json",
            version=version,
            mime_type="application/json",
            metadata=metadata or {},
        )

    def write_markdown(
        self,
        *,
        task_id: str,
        kind: str,
        content: str,
        version: int = 1,
        metadata: dict[str, Any] | None = None,
    ) -> StoredArtifact:
        return self._write(
            task_id=task_id,
            kind=kind,
            content=content,
            suffix=".md",
            version=version,
            mime_type="text/markdown",
            metadata=metadata or {},
        )

    def read_text(self, ref: str) -> str:
        path = self.resolve_ref(ref)
        return path.read_text(encoding="utf-8")

    def read_json(self, ref: str) -> Any:
        return json.loads(self.read_text(ref))

    def resolve_ref(self, ref: str) -> Path:
        if not ref.startswith("artifact://"):
            raise ValueError(f"Unsupported artifact ref: {ref}")
        relative = ref.removeprefix("artifact://")
        path = self.root / relative
        resolved_root = self.root.resolve()
        resolved_path = path.resolve()
        try:
            resolved_path.relative_to(resolved_root)
        except ValueError:
            raise ValueError(f"Artifact ref escapes root: {ref}")
        return resolved_path

    def _write(
        self,
        *,
        task_id: str,
        kind: str,
        content: str,
        suffix: str,
        version: int,
        mime_type: str,
        metadata: dict[str, Any],
    ) -> StoredArtifact:
        task_dir = self.task_dir(task_id)
        task_dir.mkdir(parents=True, exist_ok=True)

        safe_kind = self._safe_name(kind)
        filename = f"{version:03d}_{safe_kind}{suffix}"
        path = task_dir / filename
        path.write_text(content, encoding="utf-8")

        meta = {
            **metadata,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        meta_path = task_dir / f"{filename}.meta.json"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        ref = f"artifact://{self._safe_name(task_id)}/{filename}"
        return StoredArtifact(
            ref=ref,
            path=path,
            kind=kind,
            version=version,
            mime_type=mime_type,
            metadata=meta,
        )

    def _safe_name(self, value: str) -> str:
        safe = SAFE_NAME_RE.sub("_", value.strip())
        return safe.strip("._") or "artifact"
