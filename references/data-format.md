# OpenClaw Session JSONL Data Format

## File locations

```
~/.openclaw/agents/<agent-name>/sessions/<uuid>.jsonl
```

## Session file structure

Each `.jsonl` file contains one JSON object per line.

### Session header (first line)

```json
{
  "type": "session",
  "version": 3,
  "id": "<uuid>",
  "timestamp": "2026-03-24T07:01:15.974Z",
  "cwd": "/root/.openclaw/workspace"
}
```

### Message line (type=message)

```json
{
  "type": "message",
  "id": "<id>",
  "parentId": "<id>",
  "timestamp": "2026-03-24T07:11:07.923Z",
  "message": {
    "role": "assistant",
    "content": [...],
    "api": "anthropic-messages",
    "provider": "anthropic",
    "model": "claude-sonnet-4-6",
    "stopReason": "toolUse",
    "usage": {
      "input": 3,
      "output": 233,
      "cacheRead": 18240,
      "cacheWrite": 1019,
      "totalTokens": 19495,
      "cost": {
        "input": 0.000009,
        "output": 0.003495,
        "cacheRead": 0.005472,
        "cacheWrite": 0.003821,
        "total": 0.012797
      }
    }
  }
}
```

## Key fields

| Field | Description |
|-------|-------------|
| `message.model` | Model ID (e.g. `claude-sonnet-4-6`, `claude-opus-4-6`) |
| `message.provider` | Provider (e.g. `anthropic`) |
| `message.usage.cost.total` | Total cost in USD for this call |
| `message.usage.input` | Input tokens (not cached) |
| `message.usage.output` | Output tokens |
| `message.usage.cacheRead` | Cache read tokens (cheap, ~$0.0003/1k) |
| `message.usage.cacheWrite` | Cache write tokens (expensive, ~$0.0038/1k) |
| `message.stopReason` | `toolUse` or `stop` |

## Agent name extraction

The agent name is extracted from the file path:
```
.../agents/<AGENT>/sessions/<uuid>.jsonl
                   ^^^^^^^
```

## Channel detection

Channel is inferred by scanning the first ~20 lines of each session file for:
- `[cron:` prefix in message text → `cron`
- `sessionKey` in custom events containing `telegram:direct` → `telegram:direct`
- `sessionKey` containing `telegram:group` → `telegram:group`

## Excluded files

Files matching these patterns are skipped:
- `*.deleted.*`
- `*.reset.*`
