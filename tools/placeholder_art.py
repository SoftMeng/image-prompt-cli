#!/usr/bin/env python3
"""生成 README 用的占位图（SVG）。

真实截图到位后，替换 docs/screenshots/ 下的同名文件即可，本脚本即可删除。

用法：
    python3 tools/placeholder_art.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"

BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
ACCENT = "#7ee787"
PROMPT = "#79c0ff"
WARN = "#d29922"

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def terminal_preview() -> str:
    lines = [
        (PROMPT, "$ image-prompt --workspace ./out \\"),
        (PROMPT, "    --input '雨天的城市街头，一位穿米色风衣的女孩撑着黑伞' \\"),
        (PROMPT, "    --idea '清冷孤独的调子'"),
        (MUTED, ""),
        (TEXT, "模式 default（兜底）｜思考深度 low"),
        (MUTED, "中间产物 out/runs/20261207143022-default"),
        (MUTED, ""),
        (ACCENT, "交付物 out/20261207143022-雨街独行者.md"),
        (TEXT, "提示词 538 字符｜模型 MiniMax-M4｜思考深度 low"),
        (MUTED, ""),
        (TEXT, "  最终提示词  ▸  阴雨午后的城市商业街，一名二十岁左右的东亚女孩"),
        (TEXT, "  独自走在湿亮的人行道上，浅麦色皮肤，黑色及肩直发，发梢被细雨"),
        (TEXT, "  微微打湿，黑色长柄雨伞撑在头顶，透明伞面布满细小水珠…"),
    ]
    body = []
    y = 104
    for color, text in lines:
        body.append(
            f'  <text x="28" y="{y}" fill="{color}" font-family="{MONO}" '
            f'font-size="14">{_escape(text)}</text>'
        )
        y += 24
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="{y + 26}" viewBox="0 0 860 {y + 26}" role="img" aria-label="image-prompt-cli 终端执行预览">
  <rect width="860" height="{y + 26}" fill="{BG}"/>
  <rect x="0" y="0" width="860" height="44" fill="{PANEL}"/>
  <line x1="0" y1="44" x2="860" y2="44" stroke="{BORDER}" stroke-width="1"/>
  <circle cx="24" cy="22" r="5" fill="#ff7b72"/>
  <circle cx="44" cy="22" r="5" fill="#d29922"/>
  <circle cx="64" cy="22" r="5" fill="#7ee787"/>
  <text x="430" y="27" text-anchor="middle" fill="{MUTED}" font-family="{MONO}" font-size="13">image-prompt — zsh</text>
{chr(10).join(body)}
</svg>
"""


def gallery_card(title: str, subtitle: str, glyph: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="380" height="240" viewBox="0 0 380 240" role="img" aria-label="{_escape(title)}">
  <rect width="380" height="240" fill="{BG}"/>
  <rect x="16" y="16" width="348" height="208" rx="10" fill="none" stroke="{BORDER}" stroke-dasharray="5 5"/>
  <text x="190" y="112" text-anchor="middle" fill="{MUTED}" font-family="{MONO}" font-size="46">{glyph}</text>
  <text x="190" y="152" text-anchor="middle" fill="{TEXT}" font-family="{MONO}" font-size="15">{_escape(title)}</text>
  <text x="190" y="178" text-anchor="middle" fill="{WARN}" font-family="{MONO}" font-size="12">{_escape(subtitle)}</text>
</svg>
"""


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "preview.svg").write_text(terminal_preview(), encoding="utf-8")
    cards = {
        "gallery-portrait.svg": ("人像题材", "替换为真实截图", "◐"),
        "gallery-still.svg": ("静物题材", "替换为真实截图", "◑"),
        "gallery-scene.svg": ("场景题材", "替换为真实截图", "◒"),
    }
    for name, (title, subtitle, glyph) in cards.items():
        (OUT / name).write_text(gallery_card(title, subtitle, glyph), encoding="utf-8")
    print(f"占位图已生成：{OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
