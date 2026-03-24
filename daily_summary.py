#!/usr/bin/env python3
"""
Daily usage summary — meant to be run by cron.
Prints a compact Telegram-friendly summary with token counts + cost.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from parse import iter_usage_events, aggregate, fmt_cost, fmt_tokens
from datetime import datetime, timezone, timedelta
from collections import defaultdict


def progress_bar(pct, width=12):
    filled = int(pct / 100 * width)
    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


def run():
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")

    events = list(iter_usage_events())

    today_events    = [e for e in events if e["date"] == today]
    yest_events     = [e for e in events if e["date"] == yesterday]
    month_events    = [e for e in events if e["month"] == month]
    last30_events   = [e for e in events if e["date"] >= (now - timedelta(days=30)).strftime("%Y-%m-%d")]

    def totals(evs):
        return {
            "cost":       sum(e["cost_total"] for e in evs),
            "calls":      len(evs),
            "tok_input":  sum(e["tok_input"] for e in evs),
            "tok_output": sum(e["tok_output"] for e in evs),
            "tok_cr":     sum(e["tok_cache_read"] for e in evs),
            "tok_cw":     sum(e["tok_cache_write"] for e in evs),
            "tok_total":  sum(e["tok_total"] for e in evs),
        }

    t_today  = totals(today_events)
    t_yest   = totals(yest_events)
    t_last30 = totals(last30_events)
    t_month  = totals(month_events)

    # Relative bar: today vs 30-day avg
    avg_daily_tok = t_last30["tok_total"] / 30 if t_last30["tok_total"] else 1
    pct_vs_avg = min(t_today["tok_total"] / avg_daily_tok * 100, 100) if avg_daily_tok else 0
    bar = progress_bar(pct_vs_avg)

    # Agent breakdown for today (or yesterday if today empty)
    ref_events = today_events or yest_events
    ref_label  = today if today_events else yesterday
    agent_buckets = aggregate(ref_events, "agent")
    model_buckets = aggregate(ref_events, "model")
    top_agents = sorted(agent_buckets.items(), key=lambda x: -x[1]["cost_total"])[:4]

    lines = [
        f"📊 *OpenClaw Usage — {ref_label}*",
        f"",
        f"*Tokens today vs 30d avg:*",
        f"`{bar}` {pct_vs_avg:.0f}%",
        f"",
        f"*Today:*      {fmt_tokens(t_today['tok_total'])} tokens · {fmt_cost(t_today['cost'])} ({t_today['calls']} calls)",
        f"*Yesterday:*  {fmt_tokens(t_yest['tok_total'])} tokens · {fmt_cost(t_yest['cost'])}",
        f"*Last 30d:*   {fmt_tokens(t_last30['tok_total'])} tokens · {fmt_cost(t_last30['cost'])}",
        f"*Month ({month}):* {fmt_cost(t_month['cost'])}",
        f"",
    ]

    if top_agents:
        lines.append("🤖 *By agent:*")
        for agent, b in top_agents:
            lines.append(f"  • `{agent}` — {fmt_tokens(b['tok_total'])} tok · {fmt_cost(b['cost_total'])}")
        lines.append("")

    lines.append("🧠 *By model:*")
    for model, b in sorted(model_buckets.items(), key=lambda x: -x[1]["cost_total"]):
        if b["cost_total"] > 0:
            short = (model
                .replace("claude-sonnet-4-20250514", "sonnet-old")
                .replace("claude-sonnet-4-6", "sonnet")
                .replace("claude-opus-4-6", "opus")
                .replace("claude-", ""))
            lines.append(f"  • `{short}` — {fmt_tokens(b['tok_total'])} tok · {fmt_cost(b['cost_total'])}")

    # Cost breakdown
    ci  = sum(e["cost_input"] for e in ref_events)
    co  = sum(e["cost_output"] for e in ref_events)
    cr  = sum(e["cost_cache_read"] for e in ref_events)
    cw  = sum(e["cost_cache_write"] for e in ref_events)
    lines += [
        "",
        "💸 *Cost breakdown:*",
        f"  Output `{fmt_cost(co)}` · CacheWrite `{fmt_cost(cw)}`",
        f"  CacheRead `{fmt_cost(cr)}` · Input `{fmt_cost(ci)}`",
    ]

    print("\n".join(lines))


if __name__ == "__main__":
    run()
