# openclaw-usage

Usage analytics for OpenClaw — parses JSONL session files to report token usage and cost.

## Features

- 📅 Daily / weekly / monthly breakdowns
- 🤖 Per-agent breakdown (main, jarvis, monica, adeel agents...)
- 💬 Per-channel detection (telegram direct, group, cron jobs)
- 🧠 Per-model breakdown (sonnet vs opus)
- 💰 Cost type breakdown (cache write vs output vs cache read vs input)

## Usage

```bash
# Full report
python3 parse.py

# Just one section
python3 parse.py --section daily
python3 parse.py --section agents
python3 parse.py --section models
python3 parse.py --section costs

# Last N days for daily view
python3 parse.py --section daily --days 7

# Raw JSON
python3 parse.py --json

# Daily summary (compact, Telegram-friendly)
python3 daily_summary.py
```

## CLI shortcut

```bash
# Install CLI shortcut
ln -sf /root/.openclaw/workspace/openclaw-usage/parse.py /usr/local/bin/openclaw-usage
chmod +x /usr/local/bin/openclaw-usage
```

Then just run `openclaw-usage` from anywhere.

## Data source

Reads from `/root/.openclaw/agents/*/sessions/*.jsonl`
Excludes `.deleted.` and `.reset.` files.

## Cron

A daily summary cron fires at 08:00 Oslo time and sends a cost digest to Telegram.
