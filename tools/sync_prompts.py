#!/usr/bin/env python3
"""从 image-cot-gen skill 同步提示词包与样本库。

用法：
    python3 tools/sync_prompts.py [--source ~/.claude/skills/image-cot-gen]

同步方向单向：skill 是唯一事实源，CLI 侧只做适配，不新增方法论。
模式文件已写成环境中立（不含 CLI 专属动作、跨文档指代），这里只做两件事：
注入 CLI 适配说明头、替换与执行形态相关的少数几行。
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "image_prompt_cli"
DEFAULT_SOURCE = Path.home() / ".claude" / "skills" / "image-cot-gen"

MODES = ("default", "xiezhen", "few-shot", "multi-shot", "self-consistency", "rag")

ADAPTATION_HEADER = """<!-- CLI 适配（由 tools/sync_prompts.py 注入，勿手改） -->
> 本文是**模式专属知识**，与基础包拼接后作为 system prompt。
> - 参考样本由 CLI 选好并放进 user prompt 的「参考样本」段，无需自行调用脚本。
> - rag 模式在本 CLI 中以 BM25 词法检索降级实现，检索结果已在 user prompt 中给出。
> - 产出是严格 JSON（title / thinking / sections / final_prompt），由 CLI 渲染成 5 段式文档；本文「输出模板」段描述的是 final_prompt 的内容组织方式。
> - 语种与段落骨架规则见基础包「输出语言」。

"""

# 与执行形态相关、需要按 CLI 改写的少数几行
MODE_REWRITES: dict[str, tuple[tuple[str, str], ...]] = {
    "self-consistency": (
        (
            r"- \*\*文档形态\*\*[^\n]*\n- \*\*单一结构化文档形态\*\*[^\n]*",
            "- **本 CLI 产出形态**：只交付优选的那一份——路径标识、关键决策、评估矩阵与选优理由"
            "写进 thinking，不输出三份并列候选",
        ),
    ),
}


def apply_rewrites(text: str, rewrites: tuple[tuple[str, str], ...]) -> str:
    for pattern, replacement in rewrites:
        text = re.sub(pattern, replacement, text, flags=re.S)
    return text


def adapt(text: str, mode: str) -> str:
    text = apply_rewrites(text, MODE_REWRITES.get(mode, ()))
    return ADAPTATION_HEADER + text


def sync(source: Path) -> None:
    prompts = TARGET / "prompts"
    library = TARGET / "examples" / "library"
    prompts.mkdir(parents=True, exist_ok=True)
    library.mkdir(parents=True, exist_ok=True)

    for mode in MODES:
        origin = source / "references" / f"mode-{mode}.md"
        target = prompts / f"mode-{mode}.md"
        target.write_text(adapt(origin.read_text(encoding="utf-8"), mode), encoding="utf-8")
        print(f"synced {target.relative_to(ROOT)}")

    dimensions = source / "references" / "subject-dimensions.md"
    shutil.copy2(dimensions, prompts / "subject-dimensions.md")
    print(f"synced {(prompts / 'subject-dimensions.md').relative_to(ROOT)}")

    for path in sorted((source / "examples" / "library").glob("*.txt")):
        shutil.copy2(path, library / path.name)
    print(f"synced {len(list(library.glob('*.txt')))} samples -> {library.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 image-cot-gen 提示词包")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="skill 源目录")
    args = parser.parse_args()
    if not args.source.is_dir():
        print(f"找不到 skill 源目录：{args.source}")
        return 1
    sync(args.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
