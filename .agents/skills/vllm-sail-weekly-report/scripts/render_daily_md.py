#!/usr/bin/env python3
"""Render bilingual (EN + ZH, CST) daily Markdown reports into vllm-sail-daily."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))


def clean_para(text: str) -> str:
    return " ".join(text.strip().splitlines()).strip()


def render_daily_report(date_str: str, day_prs: list[dict], summary_by_num: dict[int, dict]) -> str:
    day_prs_sorted = sorted(day_prs, key=lambda p: p["mergedAt"], reverse=True)
    lines = [
        "# vLLM SAIL Merged PR Report",
        "",
        f"**Report Date:** {date_str} CST",
        "",
        f"**Total Merged PRs:** {len(day_prs_sorted)}",
        "",
        "---",
        "",
    ]

    for idx, pr in enumerate(day_prs_sorted, start=1):
        num = pr["number"]
        title = pr["title"]
        url = pr.get("url") or f"https://github.com/vllm-project/vllm-sail/pull/{num}"
        author = pr["author"]["login"]
        merged_by = pr["mergedBy"]["login"]
        merged_dt = datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00")).astimezone(CST)
        merged_time_str = merged_dt.strftime("%Y-%m-%d %H:%M:%S CST")
        files = sorted(f["path"] for f in (pr.get("files") or []))
        s = summary_by_num[num]

        lines.extend([
            f"## {idx}. [{title}]({url})",
            "",
            "",
            "### Base Information",
            "",
            f"- **PR Number:** #{num}",
            f"- **Author:** [{author}](https://github.com/{author})",
            f"- **Merged By:** [{merged_by}](https://github.com/{merged_by})",
            f"- **Merged time:** {merged_time_str}",
            f"- **Type:** `{s['pr_type']}`",
            f"- **[Changed Files]({url}/files) ({len(files)}):**",
        ])
        for fp in files:
            lines.append(f"  - `{fp}`")

        lines.extend([
            "",
            "### Summary",
            "",
            "**What changed and why**  ",
            clean_para(s["en_what_changed"]),
            "",
            "**Technical impact**  ",
            clean_para(s["en_technical_impact"]),
            "",
            "**Potential risks**  ",
            clean_para(s["en_potential_risks"]),
            "",
            "**Key insights**  ",
            clean_para(s["en_key_insights"]),
            "",
            "### 摘要",
            "",
            "**变更内容与原因**  ",
            clean_para(s["zh_what_changed"]),
            "",
            "**技术影响**  ",
            clean_para(s["zh_technical_impact"]),
            "",
            "**潜在风险**  ",
            clean_para(s["zh_potential_risks"]),
            "",
            "**核心洞察**  ",
            clean_para(s["zh_key_insights"]),
            "",
            "---",
            "",
        ])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render daily Markdown reports.")
    parser.add_argument("--prs", required=True, help="Path to week_prs.json")
    parser.add_argument("--summaries", required=True, help="Path to summaries.json")
    parser.add_argument("--repo", default=".", help="Path to vllm-sail-daily repo root")
    args = parser.parse_args()

    payload = json.loads(Path(args.prs).read_text(encoding="utf-8"))
    prs = payload["prs"] if isinstance(payload, dict) and "prs" in payload else payload
    raw_sums = json.loads(Path(args.summaries).read_text(encoding="utf-8"))

    if isinstance(raw_sums, list):
        summary_by_num = {int(item["number"]): item for item in raw_sums}
    else:
        summary_by_num = {int(k): v for k, v in raw_sums.items()}

    missing = [p["number"] for p in prs if p["number"] not in summary_by_num]
    if missing:
        raise SystemExit(f"Missing summaries for PRs: {missing}")

    by_date = defaultdict(list)
    for pr in prs:
        dt = datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00")).astimezone(CST)
        by_date[dt.strftime("%Y-%m-%d")].append(pr)

    repo_root = Path(args.repo)
    written = []
    for date_str in sorted(by_date):
        year, month, _ = date_str.split("-")
        out_dir = repo_root / year / month
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{date_str}.md"
        out_file.write_text(render_daily_report(date_str, by_date[date_str], summary_by_num), encoding="utf-8")
        written.append(str(out_file.relative_to(repo_root)))

    print(f"Rendered {len(written)} daily report(s): {', '.join(written)}")


if __name__ == "__main__":
    main()
