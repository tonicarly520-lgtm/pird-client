# pird-client

Python SDK for the PIRD product-image API.

```bash
pip install pird-client
```

## Sign up + 3-line quickstart

```python
from pird_client import Client, signup

# 1. Get your API key (20 free calls per product, no card required)
info = signup("you@example.com")
api_key = info["api_key"]      # save this — only shown once
print(api_key)                  # e.g. "pk_live_…"

# 2. Use it
client = Client(api_key=api_key)
result = client.process("flower.jpg", tone="ceremonial", language="zh")

print(result.description.title)
# → "白菊百合敬輓花籃"

print(result.clean_image_url)
# → "https://cdn.pird.tools/..." (presigned, 1-hour validity)

print(f"{result.quota.free_remaining} free calls left")
```

## What you can do

| Method | What it does | Cost per call |
|---|---|---|
| `client.process(image, tone, language, background)` | Cut background + generate listing copy | 1 credit |
| `client.describe(image, tone, language)` | Generate copy only (no image edit) | 0.2 credit |
| `client.cut(image, background)` | Cut background only | 0.8 credit |
| `client.me()` | Your account info + paid balance | free |
| `client.balance()` | Wallet + trial quotas | free |

## Tones

- `neutral` — default product listing voice
- `luxury` — high-end / premium framing
- `casual` — friendly / approachable
- `technical` — spec-sheet voice
- `ceremonial` — **帛事 / funeral / memorial** — solemn, respectful,
  multi-religion-aware (Christian / Buddhist / Taoist / generic).
  Auto-detects funeral indicators in the image; for non-funeral
  uploads falls back to general voice.

## Languages

`en`, `zh` (simplified), `zh-hant` (traditional), `ja`, `ko`.

## Error handling

```python
from pird_client import Client, QuotaExhausted, AuthError, InvalidImage

try:
    result = client.process("flower.jpg")
except QuotaExhausted as e:
    print(f"Out of credits — buy at {e.buy_url}")
except AuthError:
    print("API key invalid or revoked")
except InvalidImage as e:
    print(f"Image not accepted: {e}")
```

## Environment variables

| Var | Purpose |
|---|---|
| `PIRD_API_KEY` | Default key if you don't pass `api_key=` |
| `PIRD_BASE_URL` | Override server (for self-hosted / staging) |

## Examples

See [`examples/`](examples/) for end-to-end scripts.

## License

MIT
