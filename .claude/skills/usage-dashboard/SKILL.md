---
name: usage-dashboard
description: Show a Claude Code "Stats" usage dashboard in the chat — 26-week activity heatmap, favorite model, sessions, active days, total tokens, longest session, most active day, and the input/output/cache-read/cache-write token table. Use when the user types /usage-dashboard or asks for their usage stats, token usage, or activity dashboard.
---

# usage-dashboard

Builds the dashboard from the session transcripts Claude Code saves in `~/.claude/projects/**/*.jsonl`. Nothing is estimated: tokens, models and timestamps come straight from each assistant message's `usage` block.

## Steps

1. Generate the dashboard (stdlib Python, no installs):

   ```bash
   python3 "${CLAUDE_SKILL_DIR:-.claude/skills/usage-dashboard}/scripts/usage_dashboard.py" \
     --out /tmp/usage-dashboard.html --text
   ```

   Use a scratchpad/working-dir path for `--out` if one is provided. Options: `--projects DIR` (another transcripts folder), `--note "..."` (the grey caption under the header), `--json` (raw data only).

2. Publish it so it shows in the chat. Read the artifact `guide` (topic `pages`) if you have not this session, then publish the generated file as `index.html` with `publish_files` (title `Usage Dashboard`, icon `chart`). If publishing is unavailable, give the user the file path and the `--text` summary.

3. Reply with the link and the plain-text summary the script printed (six headline stats and the four token counts). Say how many sessions were found, because the numbers cover only transcripts on the machine that ran the script. In a cloud session that is just the cloud sessions in that container, not the user's laptop. If the user wants their laptop's numbers, they must run the skill there.

## What the page contains (mirror of Claude Code's /stats)

- Header `Stats`, a copy-to-clipboard button, an `Overview ▾` / `Models ▾` selector and an `All time ▾` / `Last 30 days` / `Last 7 days` selector. All filtering runs in the page.
- Caption line about what is counted.
- Heatmap: last 26 weeks, Monday-first rows labelled Mon/Wed/Fri, month labels underneath, grey for 0 and five blue steps for busier days, legend `0 … <busiest day's message count>`.
- Left column: Favorite model, Sessions, Active days (`active/days since first use`). Right column: Total tokens, Longest session (first to last message, wall clock), Most active day.
- Tokens table: Input, Output, Cache read, Cache write, Total.
- Footer: longest session compared with a 7-hour transatlantic flight.
- Models view: per-model token share bars with the four token types and message count.

## Notes

- Activity for the heatmap and "most active day" is message count per local day.
- Assistant messages are de-duplicated by message id + request id; subagent transcripts add tokens but not sessions.
- Total tokens = input + output + cache read + cache write.
