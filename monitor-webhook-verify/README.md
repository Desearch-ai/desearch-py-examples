# Monitor Webhook Verify

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=monitor-webhook-verify

Check that a [monitor](https://www.desearch.ai/docs/guide/apis/monitors?utm_source=github&utm_medium=referral&utm_campaign=monitor-webhook-verify) webhook delivery really comes from Desearch and was not changed on the way. Standard library only.

Each delivery carries a `Desearch-Signature` header:

```
Desearch-Signature: t=1793700041,v1=5f2c…
```

`t` is the Unix time of the delivery in seconds. `v1` is the hex HMAC-SHA256 of `<t>.<raw body>`, keyed with the monitor's `webhook_secret`. `verify` in `verify_webhook.py` checks it:

```python
TOLERANCE_SECONDS = 300  # reject a timestamp more than 5 minutes away from now


def verify(secret: str, header: str, body: bytes) -> bool:
    """True when `header` signs these exact body bytes with `secret`, within 5 minutes."""
    try:
        parts = dict(part.strip().split("=", 1) for part in header.split(","))
        timestamp, received = parts["t"], parts["v1"]
        if abs(time.time() - int(timestamp)) > TOLERANCE_SECONDS:
            return False
    except (KeyError, ValueError):
        return False
    signed = timestamp.encode() + b"." + body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), received.encode())
```

- Verify the body exactly as it arrived, as bytes, before you parse it. JSON that you parse and serialize again can have different bytes, for example different spacing, and then fails the check.
- The 5 minute limit is advice for your receiver: it stops someone from sending an old delivery again.
- `hmac.compare_digest` compares in constant time.

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # pytest only, the script itself uses the standard library
```

## Run
Sign a sample body with a throwaway secret, accept it, and reject a copy with one changed byte:
```bash
python verify_webhook.py check
```
```
signed delivery accepted: True
changed copy rejected:    True
```

Receive deliveries. Use the `webhook_secret` the API returned once when you added the webhook or rotated its secret, and provide it by name, never in code:
```bash
export DESEARCH_WEBHOOK_SECRET=...
python verify_webhook.py serve
```
The receiver listens on `http://127.0.0.1:8000/`, answers 200 to a delivery whose signature matches and 401 to one that does not. Desearch only calls public HTTPS URLs, so put it behind your HTTPS server or tunnel, then send a `monitor.test` event with `POST /desearch/monitors/{monitor_id}/webhook/test`.

## Test
```bash
python -m pytest -q
```
The tests sign bodies the way Desearch does and check a signed delivery, a changed body, the same JSON serialized again, a wrong secret, a changed timestamp, old and future timestamps and malformed headers.
