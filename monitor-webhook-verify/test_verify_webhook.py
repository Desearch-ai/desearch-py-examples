import hashlib
import hmac
import json
import time

from verify_webhook import check, sign, verify

SECRET = "whsec_test-only-not-a-real-secret"
BODY = json.dumps({"id": "5521", "type": "monitor.items.found", "items": [{"title": "café"}]}).encode()


def server_signature(secret, timestamp, body):
    """Written out again here, the way the Desearch API signs a delivery, so the test does not trust sign()."""
    digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def now():
    return int(time.time())


def test_sign_matches_server_signature():
    assert sign(SECRET, 1793700041, BODY) == server_signature(SECRET, 1793700041, BODY)


def test_accepts_signed_delivery():
    assert verify(SECRET, server_signature(SECRET, now(), BODY), BODY)


def test_accepts_spaces_after_commas():
    assert verify(SECRET, server_signature(SECRET, now(), BODY).replace(",", ", "), BODY)


def test_rejects_changed_body():
    header = server_signature(SECRET, now(), BODY)
    assert not verify(SECRET, header, BODY.replace(b"5521", b"5522"))


def test_rejects_same_json_serialized_again():
    header = server_signature(SECRET, now(), BODY)
    reserialized = json.dumps(json.loads(BODY), separators=(",", ":")).encode()
    assert json.loads(reserialized) == json.loads(BODY)
    assert not verify(SECRET, header, reserialized)


def test_rejects_wrong_secret():
    assert not verify("whsec_other", server_signature(SECRET, now(), BODY), BODY)


def test_rejects_changed_timestamp():
    signed_at = now()
    header = server_signature(SECRET, signed_at, BODY).replace(f"t={signed_at}", f"t={signed_at + 1}")
    assert not verify(SECRET, header, BODY)


def test_rejects_old_and_future_timestamps():
    assert not verify(SECRET, server_signature(SECRET, now() - 301, BODY), BODY)
    assert not verify(SECRET, server_signature(SECRET, now() + 301, BODY), BODY)
    assert verify(SECRET, server_signature(SECRET, now() - 290, BODY), BODY)


def test_rejects_malformed_headers():
    good = server_signature(SECRET, now(), BODY)
    for header in ["", "garbage", "t=abc,v1=00", good.split(",")[0], good.split(",")[1], good + ",x", good[:-1] + "é"]:
        assert not verify(SECRET, header, BODY), header


def test_check_command_passes(capsys):
    assert check()
    out = capsys.readouterr().out
    assert "signed delivery accepted: True" in out
    assert "changed copy rejected:    True" in out
    assert "whsec_" not in out
