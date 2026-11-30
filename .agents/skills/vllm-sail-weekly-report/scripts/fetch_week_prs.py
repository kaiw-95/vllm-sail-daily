#!/usr/bin/env python3
"""Fetch merged PRs from vllm-project/vllm-sail for a target ISO week (CST)."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))
PR_FIELDS = (
    "number,title,author,mergedBy,mergedAt,files,body,"
    "additions,deletions,changedFiles,url,mergeCommit,baseRefName"
)


def resolve_iso_week(week_arg: str | None) -> tuple[int, int, date, date]:
    if week_arg:
        m = re.fullmatch(r"(\d{4})-W(\d{2})", week_arg.strip())
        if not m:
            raise ValueError(f"Invalid --week format '{week_arg}', expected YYYY-WNN (e.g. 2026-W49)")
        year, week = int(m.group(1)), int(m.group(2))
    else:
        today_cst = datetime.now(CST).date()
        # Most recently completed ISO week (previous Monday..Sunday)
        last_sunday = today_cst - timedelta(days=today_cst.isoweekday())
        iso = last_sunday.isocalendar()
        year, week = iso.year, iso.week
    monday = date.fromisocalendar(year, week, 1)
    sunday = date.fromisocalendar(year, week, 7)
    return year, week, monday, sunday


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch merged PRs for an ISO week (CST).")
    parser.add_argument("--source-repo", default="vllm-project/vllm-sail")
    parser.add_argument("--week", default=None, help="ISO week in YYYY-WNN format (default: last completed week)")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--out", required=True, help="Output JSON path")
    args = parser.parse_args()

    year, week, monday, sunday = resolve_iso_week(args.week)
    week_label = f"W{week:02d}"
    date_range = f"{monday:%Y-%m-%d} ~ {sunday:%m-%d}" if monday.year == sunday.year else f"{monday:%Y-%m-%d} ~ {sunday:%Y-%m-%d}"

    cmd = [
        "gh", "pr", "list",
        "--repo", args.source_repo,
        "--state", "merged",
        "--base", "main",
        "--limit", str(args.limit),
        "--json", PR_FIELDS,
    ]
    raw = subprocess.check_output(cmd, text=True)
    all_prs = json.loads(raw)

    week_prs = []
    earlier_prs = []
    for pr in all_prs:
        dt_cst = datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00")).astimezone(CST)
        d = dt_cst.date()
        if monday <= d <= sunday:
            week_prs.append(pr)
        elif d < monday:
            earlier_prs.append((dt_cst, pr))

    week_prs.sort(key=lambda p: p["mergedAt"])
    earlier_prs.sort(key=lambda x: x[0])

    baseline_commit = ""
    baseline_date = ""
    if earlier_prs:
        b_dt, b_pr = earlier_prs[-1]
        baseline_commit = (b_pr.get("mergeCommit") or {}).get("oid", "")[:7]
        baseline_date = f"{b_dt:%m-%d}"

    end_commit = ""
    end_date = ""
    active_dates = sorted({
        datetime.fromisoformat(p["mergedAt"].replace("Z", "+00:00")).astimezone(CST).strftime("%Y-%m-%d")
        for p in week_prs
    })
    if week_prs:
        last_pr = week_prs[-1]
        end_commit = (last_pr.get("mergeCommit") or {}).get("oid", "")[:7]
        end_dt = datetime.fromisoformat(last_pr["mergedAt"].replace("Z", "+00:00")).astimezone(CST)
        end_date = f"{end_dt:%m-%d}"

    quarter = (sunday.month - 1) // 3 + 1
    payload = {
        "source_repo": args.source_repo,
        "iso_year": year,
        "iso_week": week,
        "week_label": week_label,
        "quarter": quarter,
        "start_date": monday.isoformat(),
        "end_date": sunday.isoformat(),
        "date_range": date_range,
        "pr_count": len(week_prs),
        "baseline_commit": baseline_commit,
        "baseline_date": baseline_date,
        "end_commit": end_commit,
        "end_date": end_date,
        "active_dates": active_dates,
        "prs": week_prs,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"{year}-{week_label} ({date_range} CST): {len(week_prs)} PRs | "
        f"baseline={baseline_commit or 'N/A'} ({baseline_date or 'N/A'}) | "
        f"end={end_commit or 'N/A'} ({end_date or 'N/A'}) | "
        f"active_dates={active_dates}"
    )


if __name__ == "__main__":
    main()
