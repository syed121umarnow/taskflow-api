from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import UUID

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import auth

SUPABASE_URL = "https://taskflow-test.supabase.co"
USER_ID = UUID("f0c2e826-cce9-4d18-9811-af5d22d80d59")


@pytest.fixture
def signing_keys():
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


def make_token(private_key, *, user_id=USER_ID, expires_in=timedelta(minutes=5)):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "iss": f"{SUPABASE_URL}/auth/v1",
            "iat": now,
            "exp": now + expires_in,
        },
        private_key,
        algorithm="ES256",
    )


def configure_auth(monkeypatch, public_key):
    monkeypatch.setenv("SUPABASE_URL", SUPABASE_URL)
    monkeypatch.delenv("SUPABASE_JWKS_URL", raising=False)
    monkeypatch.setattr(
        auth,
        "get_jwks_client",
        lambda jwks_url: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=public_key)
        ),
    )


def credentials(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_get_current_user_id_accepts_valid_local_es256_token(
    monkeypatch,
    signing_keys,
):
    private_key, public_key = signing_keys
    configure_auth(monkeypatch, public_key)

    assert auth.get_current_user_id(credentials(make_token(private_key))) == USER_ID


def test_get_current_user_id_rejects_bad_signature(monkeypatch, signing_keys):
    private_key, _ = signing_keys
    wrong_key = ec.generate_private_key(ec.SECP256R1())
    configure_auth(monkeypatch, wrong_key.public_key())

    with pytest.raises(HTTPException) as error:
        auth.get_current_user_id(credentials(make_token(private_key)))

    assert error.value.status_code == 401
    assert error.value.detail == "Invalid authentication token"


def test_get_current_user_id_rejects_expired_token(monkeypatch, signing_keys):
    private_key, public_key = signing_keys
    configure_auth(monkeypatch, public_key)

    token = make_token(private_key, expires_in=timedelta(seconds=-1))
    with pytest.raises(HTTPException) as error:
        auth.get_current_user_id(credentials(token))

    assert error.value.status_code == 401
    assert error.value.detail == "Token has expired"
