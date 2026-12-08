"""质量门控：把 image-cot-gen 的反向自检清单落成代码。"""

from __future__ import annotations

import re

from image_prompt_cli.models import ELEMENT_COUNT, CheckResult, PromptDoc

HARD_LIMIT = 4000

# 诉求里出现这些词，才算有明确的人像意图
PERSON_INTENT = re.compile(
    r"人|男|女|孩|少年|少女|模特|肖像|角色|脸|妆|发型|身体|背影|情侣|匠|师|者|工|员|老人|摊主|店主|骑手|司机|舞者|运动员"
    r"|\b(woman|women|man|men|girl|boys?|lady|ladies|female|male|model|person|people|bride|groom|dancer)\b"
)
PORTRAIT_DIMENSIONS = ("人物", "portrait")

# 摄影语境的“光圈”才算技法词（“灯罩投下暖黄色光圈”是视觉描述）
APERTURE_PATTERN = re.compile(r"光圈\s*[fF\d]|[大小收开调]\s*光圈")

# 段名标签泄漏：JSON 段落名被照搬进提示词正文（“场景层次：…”）
LABEL_LEAK_PATTERN = re.compile(
    r"(人物|服装|环境|构图镜头|氛围质感|场景层次|光线与时间|画面元素|空间结构|材料与肌理|材质与细节|色彩关系|材质质感|形态与结构|主体)\s*[：:]"
)

FACE_BLACKLIST: tuple[str, ...] = (
    "腮红",
    "胭脂",
    "蜜桃色面中",
    "面中带桃粉",
    "面中暖色",
    "面中粉",
    "面中带桃",
    "脸颊红晕",
    "脸颊泛粉",
    "双颊微红",
    "面颊红润",
    "日晒泛粉",
    "因日晒微微泛粉",
)

TECHNIQUE_BLACKLIST: tuple[str, ...] = (
    "柔光箱",
    "色温",
    "5200K",
    "f/1.",
    "f/2.",
    "f/4",
    "ISO 400",
    "ISO400",
    "ISO100",
    "ISO 100",
    "Phase One",
    "Contax",
    "中画幅",
    "全画幅",
    "快门速度",
    "曝光档",
)

PHOTOGRAPHER_BLACKLIST: tuple[str, ...] = (
    "Peter Lindbergh",
    "Helmut Newton",
    "Hedi Slimane",
    "Ansel Adams",
)

ABSTRACT_BLACKLIST: tuple[str, ...] = (
    "boyfriend 风",
    "Grunge Chic",
    "都市流浪感",
    "高级成衣感",
    "高级感",
)

_TERM_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("腮红/面中黑名单", FACE_BLACKLIST),
    ("摄影技法词", TECHNIQUE_BLACKLIST),
    ("摄影家人名", PHOTOGRAPHER_BLACKLIST),
    ("抽象气质词", ABSTRACT_BLACKLIST),
)


def _hits(text: str, terms: tuple[str, ...]) -> list[str]:
    lowered = text.lower()
    return [term for term in terms if term.lower() in lowered]


def banned_terms(text: str) -> list[str]:
    """返回文本命中的禁用词与摄影技法词。"""
    hits = (
        _hits(text, FACE_BLACKLIST)
        + _hits(text, TECHNIQUE_BLACKLIST)
        + _hits(text, PHOTOGRAPHER_BLACKLIST)
        + _hits(text, ABSTRACT_BLACKLIST)
        + APERTURE_PATTERN.findall(text)
    )
    return sorted(set(hits))


def run_checks(doc: PromptDoc, *, has_sample: bool, request_text: str = "") -> list[CheckResult]:
    """逐项检查产出；fail 阻断交付，warn 只告警。"""
    prompt = doc.final_prompt
    results: list[CheckResult] = []

    results.append(
        CheckResult("最终提示词非空", "pass" if prompt.strip() else "fail", f"{len(prompt)} 字符")
    )
    names = [section.name for section in doc.sections]
    empty = [section.name for section in doc.sections if not section.content.strip()]
    duplicated = len(names) != len(set(names))
    broken = len(doc.sections) != ELEMENT_COUNT or bool(empty) or duplicated
    detail = f"{len(doc.sections)} 段"
    if empty:
        detail += "｜空段：" + "、".join(empty)
    if duplicated:
        detail += "｜段落名重复"
    results.append(CheckResult("视觉要素完整", "fail" if broken else "pass", detail))

    over = len(prompt) > HARD_LIMIT
    detail = f"{len(prompt)} 字符"
    if over:
        detail += f"，超出 {len(prompt) - HARD_LIMIT}"
    results.append(CheckResult(f"提示词长度 ≤ {HARD_LIMIT}", "warn" if over else "pass", detail))

    for label, terms in _TERM_GROUPS:
        hits = _hits(prompt, terms)
        results.append(CheckResult(label, "warn" if hits else "pass", "、".join(hits)))

    aperture = APERTURE_PATTERN.findall(prompt)
    results.append(
        CheckResult(
            "摄影技法词·光圈参数",
            "warn" if aperture else "pass",
            "、".join(aperture),
        )
    )

    labels = sorted(set(LABEL_LEAK_PATTERN.findall(prompt)))
    results.append(
        CheckResult(
            "段名标签泄漏",
            "warn" if labels else "pass",
            "、".join(label + "：" for label in labels),
        )
    )

    if not has_sample:
        broken = "\n" in prompt.strip()
        results.append(
            CheckResult("单段连续（无硬换行）", "warn" if broken else "pass", "含硬换行" if broken else "")
        )

    placeholder = "【用户指定文字】" in prompt
    results.append(
        CheckResult(
            "占位符已替换",
            "warn" if placeholder else "pass",
            "含【用户指定文字】" if placeholder else "",
        )
    )

    if request_text.strip() and not PERSON_INTENT.search(request_text):
        portrait = [
            section.name
            for section in doc.sections
            if section.name.strip().lower() in PORTRAIT_DIMENSIONS
        ]
        results.append(
            CheckResult(
                "维度与题材匹配",
                "warn" if portrait else "pass",
                ("诉求未提到人物，产出含人物维度：" + "、".join(portrait)) if portrait else "",
            )
        )
    return results
