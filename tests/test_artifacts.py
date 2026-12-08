"""入库产物与文档不得包含本机绝对路径。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCANNED = (
    "e2e_workspace",
    "e2e_tests",
    "evals",
    "docs",
    "src",
    "tools",
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
)


def _scanned_files() -> list[Path]:
    files: list[Path] = []
    for entry in SCANNED:
        path = ROOT / entry
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(item for item in path.rglob("*") if item.is_file())
    return files


def test_no_local_absolute_paths_in_repository_files():
    """产物与文档里不得出现 /Users/ 或用户主目录路径。"""
    home = str(Path.home())
    markers = ["/Users/"] + ([home] if home not in ("", "/") else [])
    offenders: list[str] = []
    for path in _scanned_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if any(marker in text for marker in markers):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
