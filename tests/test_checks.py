"""质量门控：黑名单词、长度、硬换行、视觉要素完整与维度题材匹配。"""

from __future__ import annotations

from image_prompt_cli.models import CheckResult
from image_prompt_cli.pipeline.checks import HARD_LIMIT, run_checks

CUSTOM_SECTIONS = [
    {"name": "橘猫", "content": "一只毛色蓬松的橘猫"},
    {"name": "材质与细节", "content": "毛发、木纹与纸页边缘的质感"},
    {"name": "环境", "content": "旧书店靠窗的木质书架"},
    {"name": "构图镜头", "content": "中景，平视，主体居左"},
    {"name": "氛围质感", "content": "午后暖调，浮尘在光柱里浮动"},
]


def find(results: list[CheckResult], name: str) -> CheckResult:
    """按检查项名字取结果。"""
    for item in results:
        if item.name == name:
            return item
    raise AssertionError(f"没有名为「{name}」的检查项")


def test_empty_final_prompt_fails_non_empty_check(make_doc):
    """final_prompt 为空时该项 level 为 fail。"""
    item = find(run_checks(make_doc(final_prompt=""), has_sample=False), "最终提示词非空")
    assert item.level == "fail"
    assert item.failed is True


def test_blank_final_prompt_fails_non_empty_check(make_doc):
    """只有空白字符的 final_prompt 同样判 fail。"""
    item = find(run_checks(make_doc(final_prompt="   \n  "), has_sample=False), "最终提示词非空")
    assert item.level == "fail"


def test_blush_word_warns_on_face_blacklist(make_doc):
    """含"腮红"时腮红/面中黑名单项 level 为 warn。"""
    doc = make_doc(final_prompt="一位女性站在窗边，脸上有明显的腮红，背景是灰白墙面。")
    item = find(run_checks(doc, has_sample=False), "腮红/面中黑名单")
    assert item.level == "warn"
    assert "腮红" in item.detail


def test_color_temperature_word_warns_on_technique_group(make_doc):
    """含 "5200K" 时摄影技法词项 level 为 warn。"""
    doc = make_doc(final_prompt="人物在 5200K 光线下站着，背景是灰白墙面。")
    assert find(run_checks(doc, has_sample=False), "摄影技法词").level == "warn"


def test_photographer_name_warns_on_photographer_group(make_doc):
    """含 "Peter Lindbergh" 时摄影家人名项 level 为 warn。"""
    doc = make_doc(final_prompt="画面参考 Peter Lindbergh 的审美，人物站在空旷场地。")
    assert find(run_checks(doc, has_sample=False), "摄影家人名").level == "warn"


def test_prompt_over_hard_limit_warns_on_length(make_doc):
    """超过 4000 字符时长度项 level 为 warn。"""
    doc = make_doc(final_prompt="长" * (HARD_LIMIT + 1))
    item = find(run_checks(doc, has_sample=False), f"提示词长度 ≤ {HARD_LIMIT}")
    assert item.level == "warn"
    assert str(HARD_LIMIT + 1) in item.detail


def test_prompt_at_hard_limit_passes_length(make_doc):
    """正好 4000 字符不算超限。"""
    doc = make_doc(final_prompt="长" * HARD_LIMIT)
    assert find(run_checks(doc, has_sample=False), f"提示词长度 ≤ {HARD_LIMIT}").level == "pass"


def test_hard_newline_warns_when_no_sample(make_doc):
    """has_sample=False 且含换行时单段连续项 level 为 warn。"""
    doc = make_doc(final_prompt="第一行\n第二行")
    assert find(run_checks(doc, has_sample=False), "单段连续（无硬换行）").level == "warn"


def test_hard_newline_passes_when_sample_exists(make_doc):
    """有参考样本时不检查硬换行。"""
    doc = make_doc(final_prompt="第一行\n第二行")
    results = run_checks(doc, has_sample=True)
    assert all(item.name != "单段连续（无硬换行）" for item in results)


def test_clean_prompt_passes_every_check(make_doc):
    """干净提示词全部 pass。"""
    results = run_checks(make_doc(), has_sample=True)
    assert results
    assert all(item.level == "pass" for item in results)


def test_placeholder_left_in_prompt_warns(make_doc):
    """残留占位符触发告警。"""
    doc = make_doc(final_prompt="一位女性站在【用户指定文字】的位置，背景是灰白墙面。")
    assert find(run_checks(doc, has_sample=False), "占位符已替换").level == "warn"


def test_empty_section_content_fails_structure_check(make_doc):
    """段落内容被清空时视觉要素完整项判 fail。"""
    doc = make_doc()
    doc.sections[1].content = ""
    item = find(run_checks(doc, has_sample=False), "视觉要素完整")
    assert item.level == "fail"
    assert "服装" in item.detail


def test_complete_sections_pass_structure_check(make_doc):
    """5 段齐备且无空段时视觉要素完整项判 pass。"""
    item = find(run_checks(make_doc(), has_sample=False), "视觉要素完整")
    assert item.level == "pass"
    assert "5 段" in item.detail


def test_missing_section_fails_structure_check(make_doc):
    """段数不足 5 时视觉要素完整项判 fail。"""
    doc = make_doc()
    doc.sections.pop()
    item = find(run_checks(doc, has_sample=False), "视觉要素完整")
    assert item.level == "fail"
    assert "4 段" in item.detail


def test_duplicated_section_name_fails_structure_check(make_doc):
    """段落名重复时视觉要素完整项判 fail。"""
    doc = make_doc()
    doc.sections[1].name = "人物"
    item = find(run_checks(doc, has_sample=False), "视觉要素完整")
    assert item.level == "fail"
    assert "段落名重复" in item.detail


def test_custom_dimension_names_pass_structure_check(make_doc):
    """自定义维度名不算结构问题。"""
    doc = make_doc(sections=CUSTOM_SECTIONS)
    item = find(run_checks(doc, has_sample=False), "视觉要素完整")
    assert item.level == "pass"


def test_person_dimension_warns_when_request_has_no_person_intent(make_doc):
    """诉求无人像词而产出含人物维度时判 warn。"""
    item = find(
        run_checks(make_doc(), has_sample=False, request_text="一只橘猫趴在窗台上"),
        "维度与题材匹配",
    )
    assert item.level == "warn"
    assert "人物" in item.detail


def test_person_dimension_passes_when_request_mentions_person(make_doc):
    """诉求提到人物时该项不触发或判 pass。"""
    results = run_checks(make_doc(), has_sample=False, request_text="一位女性侧身站立")
    item = next((one for one in results if one.name == "维度与题材匹配"), None)
    assert item is None or item.level == "pass"


def test_person_dimension_passes_for_english_person_request(make_doc):
    """英文诉求提到人物时不误报。"""
    results = run_checks(
        make_doc(),
        has_sample=False,
        request_text="photograph of an asian woman holding a lollipop on a tiled pavement",
    )
    item = next((one for one in results if one.name == "维度与题材匹配"), None)
    assert item is None or item.level == "pass"


def test_person_dimension_warns_for_english_non_person_request(make_doc):
    """英文诉求无人像词时仍应告警。"""
    item = find(
        run_checks(
            make_doc(),
            has_sample=False,
            request_text="a ceramic bowl on a wooden table, soft daylight",
        ),
        "维度与题材匹配",
    )
    assert item.level == "warn"


def test_dimension_match_passes_without_person_dimension(make_doc):
    """产出不含人物维度时该项判 pass。"""
    doc = make_doc(sections=CUSTOM_SECTIONS)
    item = find(
        run_checks(doc, has_sample=False, request_text="一只橘猫趴在窗台上"),
        "维度与题材匹配",
    )
    assert item.level == "pass"


def test_dimension_match_check_absent_when_request_text_empty(make_doc):
    """诉求为空时不触发维度与题材匹配检查。"""
    results = run_checks(make_doc(), has_sample=False)
    assert all(one.name != "维度与题材匹配" for one in results)
