# openclaw-usage 📊

Token usage & cost analytics for [OpenClaw](https://openclaw.ai) — parses local JSONL session files with zero external API calls.

## Features

- 📅 Daily / weekly / monthly cost breakdown
- 🤖 Per-agent breakdown (main, jarvis, monica, adeel...)
- 💬 Per-channel detection (telegram:direct, telegram:group, cron)
- 🧠 Per-model breakdown (sonnet vs opus)
- 💰 Cost type breakdown (cache write vs output vs cache read)
- 📬 Compact daily Telegram digest via cron

## Install

```bash
git clone https://github.com/samjamliaison/openclaw-usage
cd openclaw-usage
ln -sf $(pwd)/scripts/parse.py /usr/local/bin/openclaw-usage
chmod +x scripts/parse.py
```

Or install as an OpenClaw skill:

```bash
clawhub install openclaw-usage
```

## Usage

```bash
# Full report (all sections)
openclaw-usage

# Specific section
openclaw-usage --section daily --days 7
openclaw-usage --section agents
openclaw-usage --section models
openclaw-usage --section costs

# Daily digest (Telegram-friendly)
python3 scripts/daily_summary.py
```

## Example output

```
============================================================
  Per-agent usage (all time)
============================================================
Agent       Cost         Calls    Output    CacheRead
-------------------------------------------------------
jarvis      $106.12      704      151.6k    17.6M
main        $32.94       474      141.8k    35.5M
monica      $10.92       291      53.8k     3.6M
...

============================================================
  Cost breakdown (all time)
============================================================
  Input tokens             $0.01    0.0%   🔵
  Output tokens            $9.11    5.8%  █ 🟠 expensive
  Cache read              $23.53   14.9%  ██ 🟢 cheap
  Cache write            $125.38   79.3%  ███████████████ 🟡
  TOTAL                  $158.03
```

## Daily digest (Telegram)

Set up a cron job at 08:00 local time to get this every morning:

```
📊 OpenClaw Usage — 2026-03-24

Today:      14.5M tokens · $10.38 (336 calls)
Yesterday:  35.7M tokens · $26.94
Last 30d:   87.5M tokens · $144.61
Month:      $111.59

🤖 By agent:
  • main   — 13.9M tok · $9.75
  • jarvis — 565k tok  · $0.53

🧠 By model:
  • sonnet — 14.0M tok · $9.93

💸 Output $1.43 · CacheWrite $5.02
   CacheRead $3.92 · Input $0.001
```

## Requirements

- Python 3.8+
- OpenClaw with Anthropic (Claude) provider
- No additional dependencies

## Contributing

PRs welcome! See [SKILL.md](SKILL.md) for skill spec.

## License

MIT
