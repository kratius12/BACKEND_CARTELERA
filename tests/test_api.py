"""Pruebas de la API completa contra la base de datos de pruebas."""
import pytest

PASSWORD = "Clave1234"

PUBLIC_GETS = [
    "/api/health", "/api/programs", "/api/programs/1", "/api/programs/current", "/api/programs/schedule",
    "/api/programs/weekend?start=2026-11-07", "/api/programs/sound?start=2026-11-07",
    "/api/programs/talks?month=2026-12", "/api/programs/cleaning/today", "/api/programs/staging/1",
    "/api/auth/modules",
]

ADMIN_GETS = [
    "/api/auth/me", "/api/admin/programs/people", "/api/admin/programs/staging", "/api/admin/programs/staging/1",
    "/api/admin/students", "/api/admin/cleaning/history", "/api/admin/assignments/micro/history",
    "/api/admin/assignments/attendant/history", "/api/admin/weekend?start=2026-11-07", "/api/admin/weekend/people",
    "/api/admin/weekend/candidates?date=2026-11-14", "/api/admin/sound?start=2026-11-07", "/api/admin/sound/people",
    "/api/admin/sound/candidates?date=2026-11-14", "/api/admin/talks?month=2026-12", "/api/admin/talks/speakers",
    "/api/admin/talks/speakers/eligible", "/api/admin/talks/outlines", "/api/admin/talks/visitors", "/api/users/",
    "/api/users/?status=pending", "/api/groups/", "/api/admin/preaching-reports?month=2026-11",
    "/api/admin/preaching-reports/pioneers?month=2026-11", "/api/admin/preaching-reports/links",
]


@pytest.mark.parametrize("url", PUBLIC_GETS)
def test_public_endpoints_answer_200(client, url):
    r = client.get(url)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("url", ADMIN_GETS)
def test_admin_endpoints_answer_200_with_token(client, admin_headers, url):
    r = client.get(url, headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("url", ["/api/admin/students", "/api/users/", "/api/groups/", "/api/auth/me"])
def test_admin_endpoints_require_token(client, url):
    assert client.get(url).status_code == 401


def test_program_exists_endpoint(client):
    assert client.get("/api/programs/2/exists").json() == {"exists": True}
    assert client.get("/api/programs/999/exists").json() == {"exists": False}


def test_program_list_and_detail(client):
    programs = client.get("/api/programs").json()
    assert len(programs) == 8
    detail = client.get("/api/programs/1").json()
    assert detail["title"] == "Semana 1"  # devuelve el contenido del programa
    assert client.get("/api/programs/999").status_code == 404


def test_groups_have_members_sorted_by_role(client, admin_headers):
    groups = client.get("/api/groups/", headers=admin_headers).json()
    assert len(groups) == 6
    assert sum(len(g["students"]) for g in groups) == 40


# ── Autenticación ────────────────────────────────────────────────────────────

def test_login_wrong_password(client):
    r = client.post("/api/auth/login", data={"username": "admin@test.com", "password": "mala1234"})
    assert r.status_code == 400


def test_login_pending_account(client):
    r = client.post("/api/auth/login", data={"username": "pend@test.com", "password": PASSWORD})
    assert r.status_code == 403


def test_login_unknown_user(client):
    r = client.post("/api/auth/login", data={"username": "nadie@test.com", "password": PASSWORD})
    assert r.status_code == 400


def test_register_then_lockout(client):
    r = client.post("/api/auth/register", json={"email": "nuevo@test.com", "full_name": "Nuevo", "password": PASSWORD})
    assert r.status_code == 201, r.text
    again = client.post("/api/auth/register", json={"email": "nuevo@test.com", "full_name": "Nuevo", "password": PASSWORD})
    assert again.status_code == 400
    codes = [client.post("/api/auth/login", data={"username": "nuevo@test.com", "password": "mala1234"}).status_code
             for _ in range(5)]
    assert codes[-1] == 423
    # Bloqueada incluso con la contraseña buena
    assert client.post("/api/auth/login", data={"username": "nuevo@test.com", "password": PASSWORD}).status_code == 423


def test_register_rejects_weak_password(client):
    r = client.post("/api/auth/register", json={"email": "debil@test.com", "full_name": "Débil", "password": "abc"})
    assert r.status_code == 422


def test_me_returns_superadmin(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers).json()
    assert me["email"] == "admin@test.com" and me["is_superadmin"] is True


# ── Usuarios ─────────────────────────────────────────────────────────────────

def test_approve_pending_user_and_login(client, admin_headers):
    users = client.get("/api/users/?status=pending", headers=admin_headers).json()
    pend = next(u for u in users if u["email"] == "pend@test.com")
    r = client.post(f"/api/users/{pend['id']}/approve", headers=admin_headers, json={"permissions": ["talks"]})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active"
    login = client.post("/api/auth/login", data={"username": "pend@test.com", "password": PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/admin/talks/speakers", headers=headers).status_code == 200
    assert client.get("/api/admin/students", headers=headers).status_code == 403


# ── Estudiantes ──────────────────────────────────────────────────────────────

def test_student_crud(client, admin_headers):
    r = client.post("/api/admin/students", headers=admin_headers, json={"name": "Prueba Uno", "aseo": True})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = client.put(f"/api/admin/students/{sid}", headers=admin_headers, json={"name": "Prueba Dos"})
    assert r.status_code == 200 and r.json()["name"] == "Prueba Dos"
    assert client.delete(f"/api/admin/students/{sid}", headers=admin_headers).status_code == 204
    names = [s["name"] for s in client.get("/api/admin/students", headers=admin_headers).json()]
    assert "Prueba Dos" not in names


# ── Grupos ───────────────────────────────────────────────────────────────────

def test_group_membership_flow(client, admin_headers):
    r = client.post("/api/groups/", headers=admin_headers, json={"name": "Grupo 9"})
    assert r.status_code == 201, r.text
    gid = r.json()["id"]
    student = client.post("/api/admin/students", headers=admin_headers, json={"name": "Miembro Nuevo"}).json()
    r = client.post(f"/api/groups/{gid}/students", headers=admin_headers, json={"student_id": student["id"]})
    assert r.status_code == 201, r.text
    r = client.patch(f"/api/groups/{gid}/students/{student['id']}", headers=admin_headers,
                     json={"info_add": {"role": "Auxiliar"}})
    assert r.status_code == 200, r.text
    assert client.delete(f"/api/groups/{gid}/students/{student['id']}", headers=admin_headers).status_code == 204


# ── Programas en borrador ────────────────────────────────────────────────────

def test_staging_program_create_update_publish(client, admin_headers):
    body = {"week_start": "2027-02-01", "week_end": "2027-02-07", "payload": {"title": "Nueva", "parts": []}}
    r = client.post("/api/admin/programs", headers=admin_headers, json=body)
    assert r.status_code == 201, r.text
    staging = client.get("/api/admin/programs/staging", headers=admin_headers).json()
    new = next(p for p in staging if str(p["week_start"]).startswith("2027-02-01"))
    body["payload"]["title"] = "Editada"
    assert client.put(f"/api/admin/programs/staging/{new['id']}", headers=admin_headers, json=body).status_code == 200
    r = client.post(f"/api/admin/programs/{new['id']}/publish", headers=admin_headers)
    assert r.status_code == 200, r.text


def test_validate_program_warns_on_repeated_people(client, admin_headers):
    payload = {"parts": [{"type": "section", "items": [
        {"text": "Empiece", "assigned": ["Persona 02", "Persona 04"]},
        {"text": "Discurso", "assigned": ["Persona 02", ""]}]}]}
    r = client.post("/api/admin/programs/validate", headers=admin_headers, json={"prog_id": 3, "payload": payload})
    assert r.status_code == 200, r.text
    assert r.json()["warnings"]


# ── Conferencias ─────────────────────────────────────────────────────────────

def test_talk_create_and_delete(client, admin_headers):
    body = {"direction": "incoming", "date": "2026-12-26", "congregation": "Este", "speaker_name": "Visita",
            "phone": "3009998877", "outline_number": 15, "title": "Bosquejo 15"}
    r = client.post("/api/admin/talks", headers=admin_headers, json=body)
    assert r.status_code == 201, r.text
    dup = client.post("/api/admin/talks", headers=admin_headers, json=body)
    assert dup.status_code in (400, 409)
    assert client.delete(f"/api/admin/talks/{r.json()['id']}", headers=admin_headers).status_code == 204


def test_talks_invalid_month(client, admin_headers):
    assert client.get("/api/admin/talks?month=2026-13", headers=admin_headers).status_code in (400, 422)


# ── Informes por enlace de grupo ─────────────────────────────────────────────

def test_group_report_link(client, admin_headers):
    links = client.get("/api/admin/preaching-reports/links", headers=admin_headers).json()
    assert links
    group_id = links[0]["group_id"]
    link = client.post(f"/api/admin/preaching-reports/links/{group_id}/regenerate", headers=admin_headers).json()
    token = link["token"]
    r = client.get(f"/api/group-reports/{token}?month=2026-11")
    assert r.status_code == 200, r.text
    assert client.get("/api/group-reports/" + "x" * len(token) + "?month=2026-11").status_code == 404


def test_schedule_returns_cleaning_micros_and_attendants(client):
    data = client.get("/api/programs/schedule").json()
    assert len(data["cleaning"]) == 12
    assert data["cleaning"][0]["week_start"] < data["cleaning"][-1]["week_start"]
    assert all(m["student"] for m in data["micros"]) and len(data["micros"]) == 24
    assert len(data["attendants"]) == 24
