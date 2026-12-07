#!/usr/bin/env python3
"""打包可分发的单目录可执行程序 + zip。

用法：
    .venv/bin/pip install ".[dev]"
    .venv/bin/python tools/package.py

产物：
    dist/image-prompt/                      单目录可执行程序（.env 放在 exe 同目录）
    dist/image-prompt-cli-<version>-<平台>.zip
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / "image_prompt_cli"
APP_NAME = "image-prompt"


def read_version() -> str:
    for line in (PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip('"')
    return "0.0.0"


def build_executable() -> Path:
    build_dir = ROOT / "build" / "pyinstaller"
    dist_dir = ROOT / "dist"
    shutil.rmtree(build_dir / APP_NAME, ignore_errors=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        APP_NAME,
        "--onedir",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(build_dir),
        "--specpath",
        str(build_dir),
        "--add-data",
        f"{PACKAGE_DIR / 'prompts'}:image_prompt_cli/prompts",
        "--add-data",
        f"{PACKAGE_DIR / 'examples'}:image_prompt_cli/examples",
        str(PACKAGE_DIR / "cli.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    return dist_dir / APP_NAME


def make_zip(dist_dir: Path, version: str) -> Path:
    platform_tag = platform.system().lower() + "-" + platform.machine()
    archive = dist_dir / f"image-prompt-cli-{version}-{platform_tag}.zip"
    archive.unlink(missing_ok=True)
    staging = dist_dir / "image-prompt-cli"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    shutil.copytree(dist_dir / APP_NAME, staging / APP_NAME)
    shutil.copy2(ROOT / ".env.example", staging / ".env.example")
    shutil.copy2(ROOT / "README.md", staging / "README.md")
    shutil.make_archive(str(archive.with_suffix("")), "zip", dist_dir, staging.name)
    shutil.rmtree(staging, ignore_errors=True)
    return archive


def main() -> int:
    parser = argparse.ArgumentParser(description="打包 image-prompt-cli")
    parser.add_argument("--skip-build", action="store_true", help="只打包 zip，不重新构建可执行程序")
    args = parser.parse_args()

    version = read_version()
    dist_dir = ROOT / "dist"
    if not args.skip_build:
        print("构建单目录可执行程序…")
        build_executable()
    archive = make_zip(dist_dir, version)
    print(f"产物：{archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
