from __future__ import annotations

from app.security import (
    decrypt_secret,
    encrypt_secret,
    hash_password,
    new_session_token,
    token_hash,
    verify_password,
)


def test_password_hash_roundtrip_and_rejection():
    digest = hash_password("CorrectHorse!2026")
    assert digest.startswith("pbkdf2_sha256$")
    assert verify_password("CorrectHorse!2026", digest)
    assert not verify_password("wrong-password", digest)


def test_secret_encryption_roundtrip_and_none():
    ciphertext = encrypt_secret("sk-test-secret-value")
    assert ciphertext and ciphertext != "sk-test-secret-value"
    assert decrypt_secret(ciphertext) == "sk-test-secret-value"
    assert decrypt_secret(None) is None
    assert encrypt_secret(None) is None


def test_session_token_hash_is_deterministic_and_not_plaintext():
    token = new_session_token()
    assert token_hash(token) == token_hash(token)
    assert token_hash(token) != token
