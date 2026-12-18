"""Configuración de las pruebas.

Usan una base de datos PostgreSQL de pruebas que se crea vacía al empezar.
Por defecto: postgresql://postgres@localhost:5432/cartelera_test
Se cambia con la variable TEST_DATABASE_URL.
"""
import os
from urllib.parse import urlparse

import psycopg2
import pytest

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres@localhost:5432/cartelera_test")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["DATABASE_PRIVATE_URL"] = ""
os.environ.setdefault("SECRET_KEY", "clave-de-pruebas-" + "x" * 32)


def _recreate_database(url: str) -> None:
    parsed = urlparse(url)
    name = parsed.path.lstrip("/")
    admin_url = url.replace(f"/{name}", "/postgres", 1)
    conn = psycopg2.connect(admin_url)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        cur.execute(f'CREATE DATABASE "{name}"')
    conn.close()


_recreate_database(TEST_DB_URL)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402,F401
from tests.seed import seed  # noqa: E402

Base.metadata.create_all(bind=engine)
seed()

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "Clave1234"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin_headers(client):
    r = client.post("/api/auth/login", data={"username": "admin@test.com", "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
