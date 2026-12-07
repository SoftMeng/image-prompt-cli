"""工作空间：交付物与中间产物的落盘结构。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RUNS_DIR = "runs"


@dataclass
class Workspace:
    root: Path

    @classmethod
    def create(cls, root: Path) -> "Workspace":
        resolved = root.expanduser().resolve()
        resolved.mkdir(parents=True, exist_ok=True)
        (resolved / RUNS_DIR).mkdir(exist_ok=True)
        return cls(resolved)

    def run_dir(self, stamp: str, mode: str) -> Path:
        base = self.root / RUNS_DIR / f"{stamp}-{mode}"
        path = base
        index = 2
        while path.exists() and any(path.iterdir()):
            path = base.with_name(f"{base.name}-{index}")
            index += 1
        path.mkdir(parents=True, exist_ok=True)
        return path

    def deliver(self, filename: str, content: str) -> Path:
        path = self.root / filename
        if path.exists():
            index = 2
            while (self.root / f"{path.stem}-{index}{path.suffix}").exists():
                index += 1
            path = self.root / f"{path.stem}-{index}{path.suffix}"
        path.write_text(content, encoding="utf-8")
        return path

    def write_text(self, path: Path, content: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_json(self, path: Path, payload: Any) -> Path:
        return self.write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))
