#!/usr/bin/env python3
"""e2e 验收测试：跑样本矩阵，逐条断言，产物写入 e2e_workspace/。

用法：
    MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python e2e_tests/run_e2e.py
    .venv/bin/python e2e_tests/run_e2e.py --only e01-mode-default,e14-multimodal-one
    .venv/bin/python e2e_tests/run_e2e.py --keep     # 保留上一次产物

退出码：0 全部通过；1 存在失败；2 参数或环境错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "e2e_tests"
WORKSPACE = ROOT / "e2e_workspace"
MATRIX = TESTS / "matrix.json"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from local_paths import sanitize_obj

from image_prompt_cli.pipeline.checks import (  # noqa: E402
    LABEL_LEAK_PATTERN,
    banned_terms,
)

HARD_LIMIT = 4000
MD_SECTIONS = ("## 一、思考过程", "## 二、视觉要素清单", "## 三、最终完整提示词")
FENCE = re.compile(r"```(.*?)```", re.S)
HEADING = re.compile(r"^### \d+\. ", re.M)


def load_matrix() -> list[dict]:
    return json.loads(MATRIX.read_text(encoding="utf-8"))


def parse_raw(raw_text: str) -> list[dict]:
    """从 response_raw.txt 取出全部文档段（自洽模式 3 段、结构重试 2 段、常规 1 段）。"""
    docs: list[dict] = []
    for segment in raw_text.split("\n\n---\n\n"):
        segment = segment.strip()
        start = segment.find("{")
        if start < 0:
            continue
        try:
            payload = json.loads(segment[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and "sections" in payload and "final_prompt" in payload:
            docs.append(payload)
    return docs
    return None


def find_deliverable(case_dir: Path, output_format: str) -> Path | None:
    suffix = f".{output_format}"
    candidates = [
        path
        for path in case_dir.glob(f"*{suffix}")
        if path.is_file() and "runs" not in path.parts
    ]
    return candidates[0] if candidates else None


def assert_case(case: dict, case_dir: Path, exit_code: int, stdout: str, stderr: str) -> dict:
    """执行 A1–A12 断言，返回逐条结果。"""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    fmt = case["output_format"]
    add("A1 退出码为 0", exit_code == 0, f"exit={exit_code} {stderr.strip()[:200]}")

    deliverable = find_deliverable(case_dir, fmt)
    add("A2 交付物存在且非空", deliverable is not None and deliverable.stat().st_size > 0,
        str(deliverable) if deliverable else "未找到交付物")

    raw_files = list(case_dir.glob("runs/*/response_raw.txt"))
    raw = raw_files[0].read_text(encoding="utf-8") if raw_files else ""
    docs = parse_raw(raw)

    if not docs:
        add("A3 md 骨架", False, "无法从 response_raw 解析文档")
        return {"id": case["id"], "passed": False, "checks": checks}

    doc = docs[0]
    final_prompt = str(doc.get("final_prompt", ""))
    thinking = str(doc.get("thinking", ""))
    sections = doc.get("sections") or []
    names = [str(s.get("name", "")) for s in sections]

    if fmt == "md":
        text = deliverable.read_text(encoding="utf-8") if deliverable else ""
        skeleton_ok = all(part in text for part in MD_SECTIONS)
        skeleton_ok = skeleton_ok and len(HEADING.findall(text)) == 5 and bool(FENCE.search(text))
        add("A3 md 骨架完整", skeleton_ok, "标题/5 个 ### 小节/``` 围栏")
        candidate_prompts = [str(item.get("final_prompt", "")) for item in docs]
        add("A10 交付物与原始响应一致", any(fp and fp in text for fp in candidate_prompts),
            "final_prompt 出现在原始响应的某一段中（自洽模式赢家为三路径之一）")
    elif fmt == "json":
        try:
            payload = json.loads(deliverable.read_text(encoding="utf-8")) if deliverable else {}
            ok = (
                isinstance(payload, dict)
                and all(key in payload for key in ("title", "thinking", "sections", "final_prompt", "meta"))
                and len(payload.get("sections") or []) == 5
            )
            add("A9 json 结构完整", ok, "字段齐全且 sections 为 5 项")
        except (json.JSONDecodeError, OSError) as exc:
            add("A9 json 结构完整", False, str(exc)[:200])
    else:
        text = deliverable.read_text(encoding="utf-8") if deliverable else ""
        add("A10 txt 内容等于最终提示词", text.strip() == final_prompt.strip(),
            f"txt {len(text.strip())} 字符 vs final_prompt {len(final_prompt.strip())} 字符")

    empty = [name for name in names if not str(name).strip()]
    add("A4 五个视觉要素齐全", len(sections) == 5 and len(set(names)) == 5 and not empty,
        f"{len(sections)} 段｜名称 {names}")

    add("A5 提示词长度合规", 0 < len(final_prompt) <= HARD_LIMIT, f"{len(final_prompt)} 字符")

    labels = sorted(set(LABEL_LEAK_PATTERN.findall(final_prompt)))
    add("A6 无段名标签泄漏", not labels, "、".join(labels))

    banned = banned_terms(final_prompt)
    add("A7 无黑名单与技法词", not banned, "、".join(banned))

    if case.get("has_sample_context"):
        add("A8 单段连续", True, "有参考样本，豁免")
    else:
        add("A8 单段连续", "\n" not in final_prompt.strip(), "含硬换行" if "\n" in final_prompt else "")

    if case.get("expect_ref_image"):
        add("A11 参考图在思考过程中被说明", "参考图" in thinking, "思考过程提及参考图" if "参考图" in thinking else "未提及")
    else:
        add("A11 参考图在思考过程中被说明", True, "非多模态样本，豁免")

    checks_files = list(case_dir.glob("runs/*/checks.json"))
    gate_fail = []
    if checks_files:
        gate = json.loads(checks_files[0].read_text(encoding="utf-8"))
        gate_fail = [item for item in gate if item.get("level") == "fail"]
    add("A12 质量门控无 fail 项", not gate_fail, "、".join(item.get("name", "") for item in gate_fail))

    return {
        "id": case["id"],
        "focus": case.get("focus", ""),
        "tags": case.get("tags", []),
        "mode": case.get("mode") or "auto",
        "effort": case["reasoning_effort"],
        "output_format": fmt,
        "passed": all(item["ok"] for item in checks),
        "exit_code": exit_code,
        "prompt_chars": len(final_prompt),
        "dimensions": names,
        "checks": checks,
    }


def run_case(case: dict, keep: bool) -> dict:
    case_dir = WORKSPACE / case["id"]
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "image_prompt_cli",
        "--workspace",
        str(case_dir),
        "--input",
        case["input"],
        "--output-format",
        case["output_format"],
        "--output-filename-format",
        case["output_filename_format"],
        "--reasoning-effort",
        case["reasoning_effort"],
    ]
    if case.get("idea"):
        command += ["--idea", case["idea"]]
    if case.get("mode"):
        command += ["--mode", case["mode"]]
    for image in case.get("input_images", []):
        command += ["--input-images", str(TESTS / image)]

    started = time.time()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    elapsed = round(time.time() - started, 1)

    result = assert_case(case, case_dir, completed.returncode, completed.stdout, completed.stderr)
    result["elapsed"] = elapsed
    result["stdout_tail"] = completed.stdout.strip()[-300:]
    result["stderr_tail"] = completed.stderr.strip()[-300:]

    checks_files = list(case_dir.glob("runs/*/checks.json"))
    if checks_files:
        shutil.copy2(checks_files[0], case_dir / "checks.json")
    (case_dir / "result.json").write_text(
        json.dumps(sanitize_obj(result, ROOT), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if not keep:
        shutil.rmtree(case_dir / "runs", ignore_errors=True)
    return result


def build_summary(matrix_cases: list[dict], aborted: str) -> dict:
    """summary 由工作区逐例 result.json 派生，--only 补跑不会丢掉既有记录。"""
    previous: dict = {}
    summary_path = WORKSPACE / "summary.json"
    if summary_path.is_file():
        previous = json.loads(summary_path.read_text(encoding="utf-8"))
    results: list[dict] = []
    for case in matrix_cases:
        path = WORKSPACE / case["id"] / "result.json"
        if path.is_file():
            results.append(json.loads(path.read_text(encoding="utf-8")))
    summary = {
        "suite": "e2e",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": os.environ.get("MY_OPENAI_MODEL_NAME", ""),
        "base_url": os.environ.get("MY_OPENAI_PROXY_URL", ""),
        "planned": len(matrix_cases),
        "executed": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "failed": sum(1 for item in results if not item["passed"]),
        "aborted": aborted,
        "assertions": 12,
        "assertions_executed": sum(len(item["checks"]) for item in results),
        "results": results,
    }
    if previous.get("model_note"):
        summary["model_note"] = previous["model_note"]
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="image-prompt-cli e2e 验收测试")
    parser.add_argument("--only", default="", help="只跑指定用例 id，逗号分隔")
    parser.add_argument("--keep", action="store_true", help="保留上一次的中间产物")
    args = parser.parse_args()

    missing = [name for name in ("MY_OPENAI_PROXY_URL", "MY_OPENAI_API_KEY", "MY_OPENAI_MODEL_NAME")
               if not os.environ.get(name)]
    if missing:
        print(f"缺少模型配置：{'、'.join(missing)}", file=sys.stderr)
        return 2

    cases = load_matrix()
    matrix_cases = cases
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        cases = [case for case in cases if case["id"] in wanted]
    if not cases:
        print("没有可跑的用例")
        return 2

    WORKSPACE.mkdir(parents=True, exist_ok=True)
    aborted = ""
    for index, case in enumerate(cases, 1):
        print(f"[{index}/{len(cases)}] {case['id']} …", flush=True)
        result = run_case(case, args.keep)
        failed = [item["name"] for item in result["checks"] if not item["ok"]]
        status = "PASS" if result["passed"] else "FAIL"
        print(
            f"    → {status}｜{result['elapsed']}s｜{result['prompt_chars']} 字符"
            + (f"｜未过：{'、'.join(failed)}" if failed else "")
        )
        if result["exit_code"] == 3:
            aborted = result.get("stderr_tail", "")
            print(f"[中止] 端点不可用，剩余 {len(cases) - index} 例跳过")
            break

    summary = build_summary(matrix_cases, aborted)
    (WORKSPACE / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"\ne2e：{summary['passed']}/{summary['executed']} 通过"
        f"（计划 {summary['planned']} 例，断言 {summary['assertions']} 条/例）"
    )
    print(f"汇总：{WORKSPACE / 'summary.json'}")
    return 0 if summary["failed"] == 0 and not aborted else 1


if __name__ == "__main__":
    raise SystemExit(main())
