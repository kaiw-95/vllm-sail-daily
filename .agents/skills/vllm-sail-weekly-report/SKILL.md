---
name: vllm-sail-weekly-report
description: >-
  Weekly Monday update workflow for vLLM SAIL: fetch the past 7 days (previous ISO week, Monday-Sunday CST) of merged PRs from vllm-project/vllm-sail, generate bilingual (EN+ZH) daily Markdown reports in kaiw-95/vllm-sail-daily, commit and push them, and append the Chinese weekly summary comment to the annual weekly report Issue (kaiw-95/vllm-sail-daily#1) while updating its Issue body index. Use whenever the user asks to run or schedule the vllm-sail weekly report, update vllm-sail-daily, or backfill a specific ISO week.
---

# vLLM SAIL Weekly Report Skill

Automates the weekly (Monday) update of:
1. **Daily bilingual Markdown reports** (`YYYY/MM/YYYY-MM-DD.md`) in this repository (`kaiw-95/vllm-sail-daily`).
2. **Annual Chinese weekly report Issue** (`vLLM SAIL 周报 · 2026`, `kaiw-95/vllm-sail-daily#1`): posts the new ISO week comment and updates the Issue body (`最新一期`, `最近 8 周`, `季度归档`).

## Repositories & Accounts

- **Upstream source repo**: `vllm-project/vllm-sail` (`main` branch only; release branches are noted separately and not double-counted).
- **Daily & weekly report repo**: `kaiw-95/vllm-sail-daily` (current repository root).
- **GitHub account**: Use `kaiw-95` (`gh auth status` to verify). Push via HTTPS credential helper so SSH key defaults do not interfere:
  ```bash
  git -c credential.helper='!gh auth git-credential' push https://github.com/kaiw-95/vllm-sail-daily.git main
  ```
- **Commit signing**: Always use `git commit -s`.
- **Keep report history clean**: Store temporary JSON/Markdown files in `/tmp/vllm-sail-weekly/` (never commit temp files into the repository).

## Terminology & Reporting Rules

- Display name: **vLLM SAIL**; hardware: **Zhenwu (真武)** (**Zhenwu 810E** / `PPU-ZW810E`, **Zhenwu M890** / `ZW-M890P`); SDK: **SAIL SDK** (`PPU_SDK`, `vllm_sail`, `PPUPlatform`).
- **Timezone**: Always **CST (UTC+8, Asia/Shanghai)** for ISO week boundaries, report dates, and merged timestamps.
- **No fabricated benchmarks**: Performance and accuracy numbers must come strictly from the PR description/files, noting hardware, baseline, and shapes. If real-device data is missing, record it explicitly under `待补数据与风险提示`.
- **Categorization**: Keep CI, Recipe, and documentation changes under `CI、Recipe 与基础设施`; do not mix them into model features or performance tables.

## Step-by-Step Procedure

Run all commands from the root of `vllm-sail-daily`.

### Step 1: Sync `main` and fetch the target week's merged PRs

1. Pull latest `main`:
   ```bash
   git -c credential.helper='!gh auth git-credential' pull --ff-only https://github.com/kaiw-95/vllm-sail-daily.git main
   ```
2. Run `fetch_week_prs.py` (defaults to the most recently completed ISO week — last Monday 00:00 CST through last Sunday 23:59 CST; pass `--week YYYY-WNN` to target a specific week):
   ```bash
   python3 .agents/skills/vllm-sail-weekly-report/scripts/fetch_week_prs.py \
     --out /tmp/vllm-sail-weekly/week_prs.json
   ```
3. Inspect the output summary (`week_label`, `start_date`, `end_date`, `pr_count`, `baseline_commit`, `end_commit`, `active_dates`).
   - If `pr_count == 0`, report that no PRs were merged to `main` during the target week and stop without creating empty files or commits.

### Step 2: Summarize each PR (Bilingual EN + ZH)

For every PR in `/tmp/vllm-sail-weekly/week_prs.json`, produce a JSON object keyed by PR number (saved to `/tmp/vllm-sail-weekly/summaries.json`):

```json
{
  "476": {
    "number": 476,
    "pr_type": "SUBSTANTIAL",
    "en_what_changed": "...",
    "en_technical_impact": "...",
    "en_potential_risks": "...",
    "en_key_insights": "...",
    "zh_what_changed": "...",
    "zh_technical_impact": "...",
    "zh_potential_risks": "...",
    "zh_key_insights": "..."
  }
}
```

- `pr_type`: `"TRIVIAL"` only for pure typos, formatting-only, or tiny doc wording tweaks with zero behavioral impact; otherwise `"SUBSTANTIAL"`.
- Each field is 2–4 concise, technical sentences in a single paragraph (no nested headings or bullet lists), grounded strictly in the PR title, changed files, and PR body.
- If the week has >15 PRs, use `run_workflow` in parallel batches of ~10 PRs (`model="flash"`) for speed and consistency.

### Step 3: Render daily Markdown files, commit, and push

1. Render all active days for the week into the repository root:
   ```bash
   python3 .agents/skills/vllm-sail-weekly-report/scripts/render_daily_md.py \
     --prs /tmp/vllm-sail-weekly/week_prs.json \
     --summaries /tmp/vllm-sail-weekly/summaries.json \
     --repo .
   ```
2. Verify `git status` shows only expected `YYYY/MM/YYYY-MM-DD.md` files and no stray artifacts.
3. Commit with `-s` and push to `kaiw-95/vllm-sail-daily` `main`:
   ```bash
   git add 2026
   git commit -s -m "W<NN> (<YYYY-MM-DD> ~ <MM-DD>)"
   git -c credential.helper='!gh auth git-credential' push https://github.com/kaiw-95/vllm-sail-daily.git main
   ```

### Step 4: Draft the Chinese weekly report comment and headline summary

Write `/tmp/vllm-sail-weekly/weekly_comment.md` in Chinese following the exact format of `kaiw-95/vllm-sail-daily#1`:

- Heading: `### vLLM SAIL 周报 W<NN>｜<YYYY-MM-DD> ~ <MM-DD>`
- Intro paragraph: PR count, CST date range, baseline commit (`https://github.com/vllm-project/vllm-sail/commit/<sha>`), end commit, and direct links to each active day's Markdown file in `https://github.com/kaiw-95/vllm-sail-daily/blob/main/YYYY/MM/YYYY-MM-DD.md`.
- Sections (always use explicit `[#NNN](https://github.com/vllm-project/vllm-sail/pull/NNN)` links so cross-repo PR references resolve cleanly):
  - `#### 模型支持与新特性` (table: `平台 | 模型 / 模块 | 变更要点 | PR`)
  - `#### 性能优化与实测` (table: `平台与模块 | 变更与实测要点 | 数据来源`)
  - `#### 缺陷修复与上游对齐` (bullet list)
  - `#### CI、Recipe 与基础设施` (grouped bullet list)
  - `#### 测试关注点` (bullet list)
  - `#### 待补数据与风险提示` (bullet list)

Also write a concise 1-paragraph Chinese executive summary to `/tmp/vllm-sail-weekly/headline.txt` for the Issue body's `## 最新一期` section.

### Step 5: Post the comment and update the annual Issue body

Run `update_weekly_issue.py`:

```bash
python3 .agents/skills/vllm-sail-weekly-report/scripts/update_weekly_issue.py \
  --repo kaiw-95/vllm-sail-daily \
  --issue 1 \
  --prs /tmp/vllm-sail-weekly/week_prs.json \
  --comment-file /tmp/vllm-sail-weekly/weekly_comment.md \
  --headline-file /tmp/vllm-sail-weekly/headline.txt
```

The script is idempotent:
- If a comment starting with `### vLLM SAIL 周报 W<NN>｜` already exists on the Issue, it exits without posting a duplicate (pass `--update-existing` to overwrite the existing comment).
- Otherwise it posts the comment, captures `#issuecomment-<id>`, updates `## 最新一期`, inserts the new row at the top of `## 最近 8 周` (keeping at most 8 rows), and inserts the row into the matching `YYYY Q<1-4>` `<details>` archive block while incrementing its `· N 期` count.

> **Year rollover**: In January of a new year (e.g. 2027), create a new annual Issue `vLLM SAIL 周报 · <YYYY>` in `kaiw-95/vllm-sail-daily`, add a link at the top of the old Issue pointing to the new one, and update `--issue` accordingly.

### Step 6: Report results to the user

Summarize:
- Daily Markdown files added/updated and the commit SHA pushed to `kaiw-95/vllm-sail-daily`.
- Link to the new weekly report comment (`https://github.com/kaiw-95/vllm-sail-daily/issues/1#issuecomment-...`).
- Key highlights and any items flagged under `待补数据与风险提示`.
