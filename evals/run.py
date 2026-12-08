#!/usr/bin/env python3
"""批量跑 evals/cases.json 里的用例，把产出与每例结果写进 evals/runs/<批次>/。

用法：
    python3 evals/run.py                      # 跑全批
    python3 evals/run.py --only c04-still-cat # 只跑指定用例（逗号分隔）
    python3 evals/run.py --batch batch2       # 指定批次名，默认按日期时间

单例失败（调用失败 / 门控 fail）只记录 status，不中断整批。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from local_paths import sanitize_obj

from image_prompt_cli.config import resolve_config, resolve_reasoning_effort
from image_prompt_cli.llm.client import LLMError, LLMTimeout, LLMUnavailable
from image_prompt_cli.models import RequestSpec
from image_prompt_cli.pipeline.run import RunError, execute, prepare

EVALS = ROOT / "evals"


def load_cases(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_case(case: dict, batch_dir: Path, config) -> dict:
    workspace = batch_dir / case["id"]
    effort = resolve_reasoning_effort(case.get("reasoning_effort", ""))
    request = RequestSpec(
        workspace=workspace,
        input=case["input"],
        output_format=case.get("output_format", "md"),
        output_filename_format="${yyyyMMddHHmmss}-${desc}",
        idea=case.get("idea", ""),
        mode=case.get("mode", ""),
        seed=case.get("seed"),
        reasoning_effort=effort,
    )
    started = time.time()
    record: dict = {
        "id": case["id"],
        "subject_type": case.get("subject_type", ""),
        "focus": case.get("focus", ""),
        "expect_dimensions": case.get("expect_dimensions"),
        "tags": case.get("tags", []),
        "mode_requested": case.get("mode", ""),
        "effort": effort,
    }
    try:
        prepared = prepare(request)
        result = execute(prepared, config)
    except (LLMUnavailable, LLMTimeout) as exc:
        record.update(
            {
                "status": "endpoint_unavailable",
                "elapsed": round(time.time() - started, 1),
                "error": f"{type(exc).__name__}: {exc}",
            }
        )
        return record
    except (RunError, LLMError, ValueError) as exc:
        record.update(
            {
                "status": "failed",
                "elapsed": round(time.time() - started, 1),
                "error": f"{type(exc).__name__}: {exc}",
            }
        )
        return record

    document = result.doc
    record.update(
        {
            "status": "ok" if not result.failed else "gate_failed",
            "elapsed": round(time.time() - started, 1),
            "mode": result.route.mode,
            "route_source": result.route.source,
            "route_matched": list(result.route.matched),
            "prompt_chars": len(document.final_prompt),
            "title": document.title,
            "dimensions": [section.name for section in document.sections],
            "thinking_chars": len(document.thinking),
            "checks": [asdict(check) for check in result.checks],
            "deliverable": str(result.output_path) if result.output_path else None,
            "run_dir": str(result.run_dir),
            "samples": result.meta.get("samples", []),
        }
    )
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="跑 image-prompt-cli 的评估用例")
    parser.add_argument("--cases", type=Path, default=EVALS / "cases.json")
    parser.add_argument("--only", default="", help="只跑指定用例 id，逗号分隔")
    parser.add_argument("--batch", default="", help="批次名，默认 batch<日期时间>")
    args = parser.parse_args()

    cases = load_cases(args.cases)
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        cases = [case for case in cases if case["id"] in wanted]
    if not cases:
        print("没有可跑的用例")
        return 1

    batch = args.batch or f"batch{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    batch_dir = EVALS / "runs" / batch
    batch_dir.mkdir(parents=True, exist_ok=True)

    config = resolve_config()
    records: list[dict] = []
    aborted = ""
    for index, case in enumerate(cases, 1):
        print(f"[{index}/{len(cases)}] {case['id']} …", flush=True)
        record = run_case(case, batch_dir, config)
        record = sanitize_obj(record, ROOT)
        records.append(record)
        (batch_dir / case["id"]).mkdir(parents=True, exist_ok=True)
        (batch_dir / case["id"] / "result.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"    → {record['status']}｜{record.get('elapsed', 0)}s"
            f"｜{record.get('prompt_chars', 0)} 字符"
            f"｜维度 {record.get('dimensions')}"
        )
        if record["status"] == "endpoint_unavailable":
            aborted = record.get("error", "")
            print(f"[中止] 端点不可用，剩余 {len(cases) - index} 例跳过：{aborted}")
            break

    index = {
        "batch": batch,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": config.model,
        "base_url": config.base_url,
        "case_count": len(records),
        "planned_count": len(cases),
        "aborted": aborted,
        "ok": sum(1 for record in records if record["status"] == "ok"),
        "failed": sum(1 for record in records if record["status"] != "ok"),
        "total_elapsed": round(sum(record.get("elapsed", 0) for record in records), 1),
        "records": records,
    }
    (batch_dir / "index.json").write_text(
        json.dumps(sanitize_obj(index, ROOT), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n批次 {batch}：成功 {index['ok']}/{index['case_count']}，总耗时 {index['total_elapsed']}s")
    print(f"结果索引：{batch_dir / 'index.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
