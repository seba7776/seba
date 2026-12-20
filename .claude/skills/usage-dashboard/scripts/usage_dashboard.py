#!/usr/bin/env python3
"""Collect Claude Code usage from saved session transcripts and render a Stats dashboard.

Reads  ~/.claude/projects/**/*.jsonl  (stdlib only), dedupes assistant messages,
and writes one self-contained HTML file (data embedded, filters run in the page).

usage:  usage_dashboard.py [--projects DIR] [--out FILE] [--json] [--text]
"""
import argparse, collections, datetime as dt, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def pretty_model(m):
    m = m or ""
    x = re.match(r"claude-(opus|sonnet|haiku|fable)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$", m)
    if x:
        return f"{x[1].title()} {x[2]}" + (f".{x[3]}" if x[3] else "")
    x = re.match(r"claude-(\d+)(?:-(\d+))?-(opus|sonnet|haiku)", m)
    if x:
        return f"{x[3].title()} {x[1]}" + (f".{x[2]}" if x[2] else "")
    return m


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


def collect(projects_dir):
    files = sorted(glob.glob(os.path.join(projects_dir, "**", "*.jsonl"), recursive=True))
    seen = set()
    daily = collections.defaultdict(lambda: [0, 0, 0, 0, 0])  # in,out,cache_read,cache_write,msgs
    sessions = {}
    for f in files:
        rel = os.path.relpath(f, projects_dir).split(os.sep)
        is_sub = len(rel) > 2  # <project>/<session>/subagents/agent-x.jsonl
        sid = rel[1] if is_sub else os.path.splitext(rel[-1])[0]
        first = last = None
        model_count = collections.Counter()
        for line in open(f, errors="replace"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = parse_ts(d.get("timestamp", "")) if d.get("timestamp") else None
            if t and d.get("type") in ("user", "assistant"):
                first = min(first, t) if first else t
                last = max(last, t) if last else t
            if d.get("type") != "assistant" or not t:
                continue
            msg = d.get("message") or {}
            u = msg.get("usage")
            model = msg.get("model")
            if not u or not model or model.startswith("<"):
                continue
            key = (msg.get("id"), d.get("requestId"))
            if key != (None, None):
                if key in seen:
                    continue
                seen.add(key)
            row = daily[(t.date().isoformat(), pretty_model(model))]
            row[0] += u.get("input_tokens", 0) or 0
            row[1] += u.get("output_tokens", 0) or 0
            row[2] += u.get("cache_read_input_tokens", 0) or 0
            row[3] += u.get("cache_creation_input_tokens", 0) or 0
            row[4] += 1
            model_count[pretty_model(model)] += 1
        if first and not is_sub:
            s = sessions.setdefault(sid, [first, last])
            s[0], s[1] = min(s[0], first), max(s[1], last)
        elif first and is_sub and sid in sessions:
            sessions[sid][1] = max(sessions[sid][1], last)
    return {
        "today": dt.datetime.now().astimezone().date().isoformat(),
        "daily": [[d, m, *v] for (d, m), v in sorted(daily.items())],
        "sessions": [[sid, a.isoformat(), b.isoformat()] for sid, (a, b) in sorted(sessions.items(), key=lambda kv: kv[1][0])],
    }


def fmt_n(n):
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            v = n / div
            return f"{v:.1f}{suf}" if v < 100 else f"{v:.0f}{suf}"
    return str(int(n))


def fmt_dur(sec):
    m = int(sec // 60)
    d, m = divmod(m, 1440)
    h, m = divmod(m, 60)
    if d:
        return f"{d}d {h}h"
    return f"{h}h {m}m" if h else f"{m}m"


def text_summary(data):
    daily, sess = data["daily"], data["sessions"]
    tot = [sum(r[i] for r in daily) for i in range(2, 7)]
    by_model = collections.Counter()
    for r in daily:
        by_model[r[1]] += sum(r[2:6])
    by_day = collections.Counter()
    for r in daily:
        by_day[r[0]] += r[6]
    days = sorted(by_day)
    span = (dt.date.fromisoformat(data["today"]) - dt.date.fromisoformat(days[0])).days + 1 if days else 0
    longest = max(((dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).total_seconds() for _, a, b in sess), default=0)
    best = max(by_day.items(), key=lambda kv: kv[1], default=("-", 0))
    return "\n".join([
        f"Favorite model: {by_model.most_common(1)[0][0] if by_model else '-'}",
        f"Sessions: {len(sess)}",
        f"Active days: {len(days)}/{span}",
        f"Total tokens: {fmt_n(sum(tot[:4]))}",
        f"Longest session: {fmt_dur(longest)}",
        f"Most active day: {best[0]} ({best[1]:,} messages)",
        f"Input {fmt_n(tot[0])} | Output {fmt_n(tot[1])} | Cache read {fmt_n(tot[2])} | Cache write {fmt_n(tot[3])}",
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projects", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--out", default="usage-dashboard.html")
    ap.add_argument("--note", default="Counts sessions saved on this machine, not sessions from other computers or the cloud.")
    ap.add_argument("--json", action="store_true", help="print collected JSON instead of writing HTML")
    ap.add_argument("--text", action="store_true", help="print a plain-text summary too")
    a = ap.parse_args()
    data = collect(a.projects)
    data["note"] = a.note
    if a.json:
        json.dump(data, sys.stdout)
        return
    tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    open(a.out, "w", encoding="utf-8").write(tpl.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/")))
    print(f"wrote {a.out}  ({len(data['sessions'])} sessions, {len(data['daily'])} day/model rows)")
    if a.text:
        print(text_summary(data))


if __name__ == "__main__":
    main()
