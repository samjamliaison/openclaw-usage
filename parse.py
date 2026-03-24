#!/usr/bin/env python3
"""
openclaw-usage — parse OpenClaw JSONL session files and report usage stats.
"""

import os
import json
import glob
import argparse
import re
from datetime import datetime, timezone, timedelta
from collections import defaultdict

SESSIONS_GLOB = "/root/.openclaw/agents/*/sessions/*.jsonl"
EXCLUDE_PATTERNS = [".deleted.", ".reset."]


def iter_usage_events(sessions_glob=SESSIONS_GLOB):
    """Yield dicts with parsed usage data from all session files."""
    files = glob.glob(sessions_glob, recursive=False)
    files = [f for f in files if not any(p in f for p in EXCLUDE_PATTERNS)]

    for filepath in files:
        # Extract agent name from path: .../agents/<agent>/sessions/...
        parts = filepath.split(os.sep)
        try:
            agent = parts[parts.index("agents") + 1]
        except (ValueError, IndexError):
            agent = "unknown"

        try:
            with open(filepath, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if obj.get("type") != "message":
                        continue

                    msg = obj.get("message", {})
                    usage = msg.get("usage")
                    if not usage or not usage.get("cost"):
                        continue

                    ts_str = obj.get("timestamp", "")
                    try:
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    except Exception:
                        continue

                    # Determine channel from session key pattern in filepath
                    # Session key is embedded in the session header (first line, type=session)
                    # We don't re-read so infer from filepath naming; channel stored below
                    cost = usage.get("cost", {})
                    yield {
                        "ts": ts,
                        "date": ts.strftime("%Y-%m-%d"),
                        "week": ts.strftime("%Y-W%W"),
                        "month": ts.strftime("%Y-%m"),
                        "agent": agent,
                        "model": msg.get("model", "unknown"),
                        "provider": msg.get("provider", "unknown"),
                        "stop_reason": msg.get("stopReason", ""),
                        "filepath": filepath,
                        # token counts
                        "tok_input": usage.get("input", 0),
                        "tok_output": usage.get("output", 0),
                        "tok_cache_read": usage.get("cacheRead", 0),
                        "tok_cache_write": usage.get("cacheWrite", 0),
                        "tok_total": usage.get("totalTokens", 0),
                        # costs
                        "cost_input": cost.get("input", 0),
                        "cost_output": cost.get("output", 0),
                        "cost_cache_read": cost.get("cacheRead", 0),
                        "cost_cache_write": cost.get("cacheWrite", 0),
                        "cost_total": cost.get("total", 0),
                    }
        except Exception:
            continue


def load_session_channels(sessions_glob=SESSIONS_GLOB):
    """
    Read session header lines to map filepath → channel type.
    Session header (type=session) contains the session key which encodes channel.
    """
    files = glob.glob(sessions_glob)
    files = [f for f in files if not any(p in f for p in EXCLUDE_PATTERNS)]
    channel_map = {}
    for filepath in files:
        try:
            with open(filepath, encoding="utf-8") as f:
                first = f.readline().strip()
                if not first:
                    continue
                obj = json.loads(first)
                if obj.get("type") == "session":
                    sid = obj.get("id", "")
                    # session key not stored in file directly; use session id
                    channel_map[filepath] = sid
        except Exception:
            continue
    return channel_map


def infer_channel(filepath):
    """
    Infer channel type from session content (first few lines).
    Keys look like: agent:main:telegram:direct:xxx  or  agent:main:cron:xxx
    We look for channel markers in the session JSON.
    """
    # Cache results per file
    if not hasattr(infer_channel, "_cache"):
        infer_channel._cache = {}
    if filepath in infer_channel._cache:
        return infer_channel._cache[filepath]

    channel = "unknown"
    try:
        with open(filepath, encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i > 20:
                    break
                try:
                    obj = json.loads(line)
                    # Look for session key in message content or custom events
                    if obj.get("type") == "custom":
                        data = obj.get("data", {})
                        key = data.get("sessionKey", "") or data.get("key", "")
                        if key:
                            channel = _channel_from_key(key)
                            break
                    # Look in message content for cron markers
                    if obj.get("type") == "message":
                        msg = obj.get("message", {})
                        content = msg.get("content", [])
                        if isinstance(content, list):
                            for part in content:
                                if isinstance(part, dict) and part.get("type") == "text":
                                    text = part.get("text", "")
                                    if text.startswith("[cron:"):
                                        channel = "cron"
                                        break
                        if channel != "unknown":
                            break
                except Exception:
                    continue
    except Exception:
        pass

    infer_channel._cache[filepath] = channel
    return channel


def _channel_from_key(key):
    key = key.lower()
    if "cron" in key:
        return "cron"
    if "telegram" in key and "group" in key:
        return "telegram:group"
    if "telegram" in key and "direct" in key:
        return "telegram:direct"
    if "telegram" in key:
        return "telegram"
    if "discord" in key and "group" in key:
        return "discord:group"
    if "discord" in key:
        return "discord"
    if "whatsapp" in key:
        return "whatsapp"
    if "signal" in key:
        return "signal"
    if "main" in key:
        return "main"
    return "other"


def aggregate(events, group_by):
    """Aggregate events by one or more group_by keys."""
    buckets = defaultdict(lambda: {
        "calls": 0,
        "tok_input": 0, "tok_output": 0,
        "tok_cache_read": 0, "tok_cache_write": 0, "tok_total": 0,
        "cost_input": 0, "cost_output": 0,
        "cost_cache_read": 0, "cost_cache_write": 0, "cost_total": 0,
    })
    for e in events:
        if isinstance(group_by, list):
            key = tuple(e.get(g, "?") for g in group_by)
        else:
            key = e.get(group_by, "?")
        b = buckets[key]
        b["calls"] += 1
        for field in ["tok_input", "tok_output", "tok_cache_read", "tok_cache_write", "tok_total",
                      "cost_input", "cost_output", "cost_cache_read", "cost_cache_write", "cost_total"]:
            b[field] += e.get(field, 0)
    return buckets


def fmt_cost(v):
    return f"${v:.4f}"


def fmt_tokens(v):
    if v >= 1_000_000:
        return f"{v/1_000_000:.1f}M"
    if v >= 1_000:
        return f"{v/1_000:.1f}k"
    return str(v)


def print_table(title, rows, cols, headers):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")
    col_widths = [max(len(str(h)), max((len(str(r[i])) for r in rows), default=0)) + 2
                  for i, h in enumerate(headers)]
    header_line = "  ".join(str(h).ljust(col_widths[i]) for i, h in enumerate(headers))
    print(header_line)
    print("-" * len(header_line))
    for row in rows:
        print("  ".join(str(row[i]).ljust(col_widths[i]) for i in range(len(headers))))


def report_daily(events, days=30):
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=days)).strftime("%Y-%m-%d")
    filtered = [e for e in events if e["date"] >= cutoff]
    buckets = aggregate(filtered, "date")
    rows = []
    for date in sorted(buckets.keys()):
        b = buckets[date]
        rows.append([
            date,
            fmt_cost(b["cost_total"]),
            b["calls"],
            fmt_tokens(b["tok_input"]),
            fmt_tokens(b["tok_output"]),
            fmt_tokens(b["tok_cache_read"]),
            fmt_cost(b["cost_cache_read"]),
        ])
    total_cost = sum(b["cost_total"] for b in buckets.values())
    rows.append(["TOTAL", fmt_cost(total_cost), sum(b["calls"] for b in buckets.values()), "", "", "", ""])
    print_table(f"Daily usage (last {days} days)", rows,
                None, ["Date", "Cost", "Calls", "Input", "Output", "CacheRead", "CacheReadCost"])


def report_weekly(events):
    buckets = aggregate(events, "week")
    rows = []
    for week in sorted(buckets.keys())[-12:]:
        b = buckets[week]
        rows.append([week, fmt_cost(b["cost_total"]), b["calls"], fmt_tokens(b["tok_total"])])
    print_table("Weekly usage (last 12 weeks)", rows, None, ["Week", "Cost", "Calls", "Total tokens"])


def report_monthly(events):
    buckets = aggregate(events, "month")
    rows = []
    for month in sorted(buckets.keys()):
        b = buckets[month]
        rows.append([month, fmt_cost(b["cost_total"]), b["calls"],
                     fmt_tokens(b["tok_input"]), fmt_tokens(b["tok_output"]),
                     fmt_tokens(b["tok_cache_read"])])
    print_table("Monthly usage (all time)", rows, None,
                ["Month", "Cost", "Calls", "Input", "Output", "CacheRead"])


def report_agents(events):
    buckets = aggregate(events, "agent")
    rows = []
    for agent in sorted(buckets.keys(), key=lambda a: -buckets[a]["cost_total"]):
        b = buckets[agent]
        rows.append([agent, fmt_cost(b["cost_total"]), b["calls"],
                     fmt_tokens(b["tok_output"]), fmt_tokens(b["tok_cache_read"])])
    print_table("Per-agent usage (all time)", rows, None,
                ["Agent", "Cost", "Calls", "Output", "CacheRead"])


def report_channels(events):
    # Enrich events with channel
    enriched = []
    for e in events:
        e = dict(e)
        e["channel"] = infer_channel(e["filepath"])
        enriched.append(e)
    buckets = aggregate(enriched, "channel")
    rows = []
    for ch in sorted(buckets.keys(), key=lambda c: -buckets[c]["cost_total"]):
        b = buckets[ch]
        rows.append([ch, fmt_cost(b["cost_total"]), b["calls"], fmt_tokens(b["tok_total"])])
    print_table("Per-channel usage (all time)", rows, None,
                ["Channel", "Cost", "Calls", "Total tokens"])


def report_models(events):
    buckets = aggregate(events, "model")
    rows = []
    for model in sorted(buckets.keys(), key=lambda m: -buckets[m]["cost_total"]):
        b = buckets[model]
        rows.append([model, fmt_cost(b["cost_total"]), b["calls"],
                     fmt_tokens(b["tok_output"]), fmt_cost(b["cost_output"]),
                     fmt_cost(b["cost_cache_read"])])
    print_table("Per-model usage (all time)", rows, None,
                ["Model", "TotalCost", "Calls", "Output", "OutputCost", "CacheReadCost"])


def report_cost_breakdown(events):
    totals = {
        "cost_input": 0, "cost_output": 0,
        "cost_cache_read": 0, "cost_cache_write": 0, "cost_total": 0
    }
    for e in events:
        for k in totals:
            totals[k] += e.get(k, 0)
    total = totals["cost_total"] or 1
    print(f"\n{'='*60}")
    print(f"  Cost breakdown (all time)")
    print(f"{'='*60}")
    items = [
        ("Input tokens",       totals["cost_input"],       "🔵"),
        ("Output tokens",      totals["cost_output"],      "🟠 expensive"),
        ("Cache read",         totals["cost_cache_read"],  "🟢 cheap"),
        ("Cache write",        totals["cost_cache_write"], "🟡"),
    ]
    for label, cost, note in items:
        pct = cost / total * 100
        bar = "█" * int(pct / 5)
        print(f"  {label:<20} {fmt_cost(cost):>10}  {pct:5.1f}%  {bar} {note}")
    print(f"  {'TOTAL':<20} {fmt_cost(totals['cost_total']):>10}")


def main():
    parser = argparse.ArgumentParser(description="OpenClaw usage stats")
    parser.add_argument("--days", type=int, default=30, help="Days for daily report (default 30)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of tables")
    parser.add_argument("--section", choices=["daily", "weekly", "monthly", "agents", "channels", "models", "costs", "all"],
                        default="all", help="Which section to show")
    args = parser.parse_args()

    print("Loading session data...", flush=True)
    events = list(iter_usage_events())
    print(f"Loaded {len(events):,} usage events from {len(set(e['filepath'] for e in events)):,} session files.")

    if args.json:
        print(json.dumps(events, default=str, indent=2))
        return

    s = args.section
    if s in ("daily", "all"):
        report_daily(events, days=args.days)
    if s in ("weekly", "all"):
        report_weekly(events)
    if s in ("monthly", "all"):
        report_monthly(events)
    if s in ("agents", "all"):
        report_agents(events)
    if s in ("channels", "all"):
        report_channels(events)
    if s in ("models", "all"):
        report_models(events)
    if s in ("costs", "all"):
        report_cost_breakdown(events)

    print()


if __name__ == "__main__":
    main()
