"""Exercise catalog, seed script and admin CRUD."""

from sqlalchemy import func, select

from app.db.models.exercise import CueDef, ExerciseType
from app.db.models.ops import AuditLog
from scripts.seed_exercises import EXERCISES, build_ml_config, seed
from tests.conftest import run_db

API = "/api/v1"


def test_seed_is_idempotent(catalog):
    async def counts(db):
        return (
            await db.scalar(select(func.count(ExerciseType.id))),
            await db.scalar(select(func.count(CueDef.id))),
        )

    before = run_db(counts)
    run_db(lambda db: seed(db, references={}))
    assert run_db(counts) == before == (10, 60)


def test_experimental_flag_rules():
    squat = EXERCISES[0]
    assert build_ml_config(squat, {}, "/nowhere")["experimental"] is True
    reliable = {"BodyWeightSquats": {"rule_reliable": True}}
    assert build_ml_config(squat, reliable, "/nowhere")["experimental"] is False
    assert build_ml_config(squat, {}, "/nowhere")["ml_available"] is False


def test_list_and_detail(client, user, catalog):
    page = client.get(f"{API}/exercises", headers=user["headers"]).json()
    assert page["total"] == 10
    squat = page["items"][0]
    assert squat["slug"] == "squat" and squat["supports_recognition"] and squat["experimental"]
    detail = client.get(f"{API}/exercises/squat", headers=user["headers"]).json()
    assert len(detail["cues"]) == 6
    assert "Right knee is caving inward" in detail["common_mistakes"]
    assert client.get(f"{API}/exercises/nope", headers=user["headers"]).status_code == 404
    assert client.get(f"{API}/exercises").status_code == 401


def test_admin_routes_need_admin(client, user, catalog):
    body = {"slug": "plank", "name": "Plank", "met_value": 3}
    url = f"{API}/admin/exercises"
    assert client.post(url, json=body).status_code == 401
    assert client.post(url, json=body, headers=user["headers"]).status_code == 403


def test_admin_exercise_and_cue_crud(client, admin, catalog):
    h = admin["headers"]
    body = {"slug": "plank", "name": "Plank", "met_value": 3}
    created = client.post(f"{API}/admin/exercises", json=body, headers=h)
    assert created.status_code == 201
    exercise_id = created.json()["id"]
    assert client.post(f"{API}/admin/exercises", json=body, headers=h).status_code == 409

    patched = client.patch(
        f"{API}/admin/exercises/{exercise_id}", json={"name": "Front plank"}, headers=h
    )
    assert patched.json()["name"] == "Front plank"
    missing = client.patch(f"{API}/admin/exercises/999", json={"name": "x"}, headers=h)
    assert missing.status_code == 404

    cue = {"code": "hip_sag", "joint": "hips", "phase": "bottom", "message": "Lift your hips"}
    url = f"{API}/admin/exercises/{exercise_id}/cues"
    made = client.post(url, json=cue, headers=h)
    assert made.status_code == 201
    assert client.post(url, json=cue, headers=h).status_code == 409
    cue_url = f"{API}/admin/cues/{made.json()['id']}"
    assert (
        client.patch(cue_url, json={"severity": "error"}, headers=h).json()["severity"] == "error"
    )
    assert client.patch(cue_url, json={"severity": "loud"}, headers=h).status_code == 422
    assert client.delete(cue_url, headers=h).status_code == 200
    assert client.delete(cue_url, headers=h).status_code == 404

    assert client.delete(f"{API}/admin/exercises/{exercise_id}", headers=h).status_code == 200
    assert client.get(f"{API}/exercises/plank", headers=h).status_code == 404
    assert client.delete(f"{API}/admin/exercises/999", headers=h).status_code == 404

    async def actions(db):
        return list(
            await db.scalars(select(AuditLog.action).where(AuditLog.user_id == admin["id"]))
        )

    assert f"admin:DELETE /api/v1/admin/exercises/{exercise_id}" in run_db(actions)
