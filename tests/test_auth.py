from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.core.security import create_token, decode_token, hasher


def test_password_hash_is_not_plaintext_and_verifies():
    raw = "SuperSecret123!"
    hashed = hasher.hash(raw)
    assert hashed != raw
    assert hasher.verify(raw, hashed) is True
    assert hasher.verify("WrongPassword", hashed) is False


def test_access_and_refresh_tokens_roundtrip():
    access, access_jti, _ = create_token("user-123", "access", timedelta(minutes=15))
    refresh, refresh_jti, _ = create_token("user-123", "refresh", timedelta(days=7))

    access_payload = decode_token(access, "access")
    assert access_payload["sub"] == "user-123"
    assert access_payload["type"] == "access"
    assert access_payload["jti"] == access_jti

    refresh_payload = decode_token(refresh, "refresh")
    assert refresh_payload["sub"] == "user-123"
    assert refresh_payload["type"] == "refresh"
    assert refresh_payload["jti"] == refresh_jti


def test_decode_token_rejects_wrong_kind():
    refresh, _, _ = create_token("user-123", "refresh", timedelta(days=7))
    with pytest.raises(HTTPException) as exc:
        decode_token(refresh, "access")
    assert exc.value.status_code == 401


def test_invalid_token_raises_401():
    with pytest.raises(HTTPException) as exc:
        decode_token("not.a.valid.jwt", "access")
    assert exc.value.status_code == 401