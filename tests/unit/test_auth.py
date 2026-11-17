"""Unit tests for JWT token creation and decoding."""

import jwt

from app.auth import create_access_token, decode_access_token
from app.config import settings


def test_token_round_trip():
    token = create_access_token(42)
    assert decode_access_token(token) == 42


def test_expired_token_rejected():
    token = create_access_token(42, expires_minutes=-1)
    assert decode_access_token(token) is None


def test_tampered_token_rejected():
    token = create_access_token(42)
    assert decode_access_token(token[:-2] + "xx") is None


def test_token_signed_with_other_key_rejected():
    token = jwt.encode({"sub": "42"}, "a-completely-different-signing-key-1234567890", algorithm=settings.JWT_ALGORITHM)
    assert decode_access_token(token) is None


def test_token_without_subject_rejected():
    token = jwt.encode({"foo": "bar"}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert decode_access_token(token) is None


def test_garbage_token_rejected():
    assert decode_access_token("not-a-token") is None