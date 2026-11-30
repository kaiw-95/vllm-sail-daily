#!/usr/bin/env python3
"""Post a weekly summary comment to the annual Issue and update its index body."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path


def gh_json(cmd: list[str]) -> dict | list:
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def insert_row_in_table(section: str, new_row: str, week_label: str, max_rows: int | None = None) -> str:
    lines = section.splitlines()
    sep_idx = None
    for i, line in enumerate(lines):
        if line.strip().startswith("| ---"):
            sep_idx = i
            break
    if sep_idx is None:
        return section

    data_start = sep_idx + 1
    data_end = data_start
    while data_end < len(lines) and lines[data_end].strip().startswith("|"):
        data_end += 1

    existing_rows = [
        r for r in lines[data_start:data_end]
        if not re.match(rf"^\|\s*{re.escape(week_label)}\s*\|", r.strip())
    ]
    updated_rows = [new_row] + existing_rows
    if max_rows is not None:
        updated_rows = updated_rows[:max_rows]

    return "\n".join(lines[:data_start] + updated_rows + lines[data_end:])


def update_issue_body(
    body: str,
    week_label: str,
    date_range: str,
    pr_count: int,
    end_commit: str,
    source_repo: str,
    comment_anchor: str,
    headline: str,
    year: int,
    quarter: int,
) -> str:
    commit_cell = f"[`{end_commit}`](https://github.com/{source_repo}/commit/{end_commit})" if end_commit else "—"
    new_row = f"| {week_label} | {date_range} | {pr_count} | {commit_cell} | [查看]({comment_anchor}) |"

    # 1. Update ## 最新一期
    latest_block = (
        f"## 最新一期\n\n"
        f"**{week_label}（{date_range}）｜{pr_count} 个 PR**\n\n"
        f"{headline.strip()}\n"
    )
    body = re.sub(
        r"## 最新一期\n.*?(?=\n---\n\n## 最近 8 周)",
        latest_block,
        body,
        count=1,
        flags=re.S,
    )

    # 2. Update ## 最近 8 周 (max 8 rows)
    recent_m = re.search(r"(## 最近 8 周\n.*?)(?=\n---\n\n## 季度归档)", body, flags=re.S)
    if recent_m:
        updated_recent = insert_row_in_table(recent_m.group(1), new_row, week_label, max_rows=8)
        body = body[:recent_m.start(1)] + updated_recent + body[recent_m.end(1):]

    # 3. Update matching quarter <details> block
    q_pattern = re.compile(
        rf"(<details>\s*<summary><b>{year} Q{quarter}（[^）]+）· )(\d+)( 期</b></summary>\s*)(.*?)(\s*</details>)",
        flags=re.S,
    )
    qm = q_pattern.search(body)
    if qm:
        inner = qm.group(4).strip()
        if inner == "暂无记录。" or "| ---" not in inner:
            new_inner = (
                "| 周次 | 日期区间（CST） | PR 数 | 期末 commit | 全文 |\n"
                "| --- | --- | ---: | --- | --- |\n"
                f"{new_row}"
            )
            new_count = 1
        else:
            new_inner = insert_row_in_table(inner, new_row, week_label, max_rows=None)
            data_rows = [
                l for l in new_inner.splitlines()
                if l.strip().startswith("| W")
            ]
            new_count = len(data_rows)
        replacement = f"{qm.group(1)}{new_count}{qm.group(3)}\n{new_inner}\n{qm.group(5)}"
        body = body[:qm.start()] + replacement + body[qm.end():]

    return body


def main() -> None:
    parser = argparse.ArgumentParser(description="Post weekly comment and update annual Issue body.")
    parser.add_argument("--repo", default="kaiw-95/vllm-sail-daily")
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--prs", required=True, help="Path to week_prs.json")
    parser.add_argument("--comment-file", required=True, help="Markdown file for the weekly comment")
    parser.add_argument("--headline-file", required=True, help="One-paragraph Chinese headline summary")
    parser.add_argument("--update-existing", action="store_true", help="Update existing comment if week already posted")
    args = parser.parse_args()

    meta = json.loads(Path(args.prs).read_text(encoding="utf-8"))
    week_label = meta["week_label"]
    date_range = meta["date_range"]
    pr_count = meta["pr_count"]
    end_commit = meta.get("end_commit", "")
    source_repo = meta.get("source_repo", "vllm-project/vllm-sail")
    year = meta["iso_year"]
    quarter = meta["quarter"]
    headline = Path(args.headline_file).read_text(encoding="utf-8").strip()

    issue_data = gh_json([
        "gh", "issue", "view", str(args.issue),
        "--repo", args.repo,
        "--json", "body,comments",
    ])

    marker = f"### vLLM SAIL 周报 {week_label}｜"
    existing_comment = None
    for c in issue_data.get("comments", []):
        if (c.get("body") or "").lstrip().startswith(marker):
            existing_comment = c
            break

    if existing_comment:
        comment_url = existing_comment["url"]
        if not args.update_existing:
            print(f"Comment for {week_label} already exists: {comment_url} (use --update-existing to overwrite)")
            return
        m = re.search(r"issuecomment-(\d+)", comment_url)
        if not m:
            raise SystemExit(f"Could not parse comment ID from {comment_url}")
        comment_id = m.group(1)
        comment_body = Path(args.comment_file).read_text(encoding="utf-8")
        subprocess.check_call([
            "gh", "api", f"repos/{args.repo}/issues/comments/{comment_id}",
            "-X", "PATCH", "-f", f"body={comment_body}",
        ])
        anchor = f"#issuecomment-{comment_id}"
        print(f"Updated existing comment: {comment_url}")
    else:
        comment_url = subprocess.check_output([
            "gh", "issue", "comment", str(args.issue),
            "--repo", args.repo,
            "--body-file", args.comment_file,
        ], text=True).strip()
        m = re.search(r"(#issuecomment-\d+)", comment_url)
        if not m:
            raise SystemExit(f"Could not parse anchor from gh output: {comment_url}")
        anchor = m.group(1)
        print(f"Posted new comment: {comment_url}")

    new_body = update_issue_body(
        body=issue_data["body"],
        week_label=week_label,
        date_range=date_range,
        pr_count=pr_count,
        end_commit=end_commit,
        source_repo=source_repo,
        comment_anchor=anchor,
        headline=headline,
        year=year,
        quarter=quarter,
    )

    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
        tf.write(new_body)
        tmp_body_path = tf.name

    subprocess.check_call([
        "gh", "issue", "edit", str(args.issue),
        "--repo", args.repo,
        "--body-file", tmp_body_path,
    ])
    Path(tmp_body_path).unlink(missing_ok=True)
    print(f"Updated Issue #{args.issue} body with {week_label} ({anchor})")


if __name__ == "__main__":
    main()
