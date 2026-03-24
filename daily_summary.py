#!/usr/bin/env python3
"""
Daily usage summary — meant to be run by cron.
Prints a compact Telegram-friendly summary of yesterday's usage.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from parse import iter_usage_events, aggregate, fmt_cost, fmt_tokens
from datetime import datetime, timezone, timedelta
from collections import defaultdict

def run():
    now = datetime.now(timezone.utc)
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    today = now.strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")

    events = list(iter_usage_events())

    # Yesterday
    day_events = [e for e in events if e["date"] == yesterday]
    # This month
    month_events = [e for e in events if e["month"] == month]

    if not day_events:
        print(f"📊 *Usage: {yesterday}*\nNo activity recorded.")
        return

    day_buckets = aggregate(day_events, "agent")
    model_buckets = aggregate(day_events, "model")
    month_total = sum(e["cost_total"] for e in month_events)
    day_total = sum(e["cost_total"] for e in day_events)
    day_calls = len(day_events)

    # Top agents
    top_agents = sorted(day_buckets.items(), key=lambda x: -x[1]["cost_total"])[:5]

    lines = [
        f"📊 *Daily Usage — {yesterday}*",
        f"",
        f"💰 *Total cost:* {fmt_cost(day_total)} ({day_calls} calls)",
        f"📅 *Month to date:* {fmt_cost(month_total)} ({month})",
        f"",
        f"🤖 *By agent:*",
    ]
    for agent, b in top_agents:
        lines.append(f"  • `{agent}` — {fmt_cost(b['cost_total'])} ({b['calls']} calls)")

    lines += ["", "🧠 *By model:*"]
    for model, b in sorted(model_buckets.items(), key=lambda x: -x[1]["cost_total"]):
        if b["cost_total"] > 0:
            lines.append(f"  • `{model}` — {fmt_cost(b['cost_total'])}")

    # Cost type breakdown
    cost_input = sum(e["cost_input"] for e in day_events)
    cost_output = sum(e["cost_output"] for e in day_events)
    cost_cr = sum(e["cost_cache_read"] for e in day_events)
    cost_cw = sum(e["cost_cache_write"] for e in day_events)

    lines += [
        "",
        "💸 *Cost breakdown:*",
        f"  • Output: {fmt_cost(cost_output)} | Cache write: {fmt_cost(cost_cw)}",
        f"  • Cache read: {fmt_cost(cost_cr)} | Input: {fmt_cost(cost_input)}",
    ]

    print("\n".join(lines))

if __name__ == "__main__":
    run()
