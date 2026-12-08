"""Seguridad, permisos y esquemas: funciones sin base de datos."""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from pydantic import ValidationError

from app.core import security
from app.core.config import settings
from app.core.permissions import ALL_MODULES, clean_permissions, effective_permissions, has_permission
from app.crud.crud_user import is_locked
from app.schemas.user import RegisterRequest


def test_password_hash_and_verify():
    hashed = security.get_password_hash("Clave1234")
    assert hashed != "Clave1234"
    assert security.verify_password("Clave1234", hashed)
    assert not security.verify_password("otra", hashed)


def test_verify_password_bad_hash_returns_false():
    assert security.verify_password("x", "no-es-un-hash") is False


def test_verify_password_timing_safe_without_user():
    assert security.verify_password_timing_safe("Clave1234", None) is False
    assert security.verify_password_timing_safe("Clave1234", security.get_password_hash("Clave1234"))


def test_access_token_contains_claims_and_expiry():
    token = security.create_access_token({"sub": "a@b.com"}, expires_delta=timedelta(minutes=5))
    data = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert data["sub"] == "a@b.com"
    assert 0 < data["exp"] - data["iat"] <= 5 * 60 + 1


def test_expired_token_is_rejected():
    token = security.create_access_token({"sub": "x"}, expires_at=datetime.now(timezone.utc) - timedelta(seconds=5))
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def test_hash_token_is_stable_sha256():
    assert security.hash_token("abc") == security.hash_token("abc")
    assert len(security.hash_token("abc")) == 64


def test_utcnow_is_naive():
    assert security.utcnow().tzinfo is None


def test_clean_permissions_filters_and_orders():
    assert clean_permissions(["users", "nope", "programs", "users"]) == ["programs", "users"]
    assert clean_permissions(None) == []


def test_effective_and_has_permission():
    admin = SimpleNamespace(is_superadmin=True, permissions=[])
    user = SimpleNamespace(is_superadmin=False, permissions=["talks"])
    assert effective_permissions(admin) == ALL_MODULES
    assert effective_permissions(user) == ["talks"]
    assert has_permission(admin, "users") and has_permission(user, "talks")
    assert not has_permission(user, "users")


def test_is_locked():
    now = datetime(2026, 1, 1, 12)
    assert is_locked(SimpleNamespace(locked_until=now + timedelta(minutes=1)), now)
    assert not is_locked(SimpleNamespace(locked_until=now - timedelta(minutes=1)), now)
    assert not is_locked(SimpleNamespace(locked_until=None), now)


@pytest.mark.parametrize("password", ["corta1", "solotexto", "12345678"])
def test_register_rejects_weak_passwords(password):
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@b.com", full_name="Ana", password=password)


def test_register_accepts_valid_payload():
    r = RegisterRequest(email="a@b.com", full_name="Ana Pérez", password="Clave1234")
    assert r.full_name == "Ana Pérez"


def test_register_rejects_bad_email():
    with pytest.raises(ValidationError):
        RegisterRequest(email="no-es-correo", full_name="Ana", password="Clave1234")
