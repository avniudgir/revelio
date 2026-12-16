from __future__ import annotations

import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient

from backend.database import Base, get_engine
from backend.main import app
from backend.security import SlidingWindowRateLimiter, hash_password

os.environ["ADMIN_USERNAME"] = "moderator"
os.environ["ADMIN_PASSWORD_HASH"] = hash_password("test-password-with-enough-length")


def admin_headers(username: str = "moderator", password: str = "test-password-with-enough-length") -> dict[str, str]:
    import base64

    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture
def client(request: pytest.FixtureRequest):
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app, client=(f"test-{request.node.name}", 8000)) as test_client:
        yield test_client


def test_submission_stays_hidden_until_approved_and_can_be_reported(client: TestClient) -> None:
    response = client.post("/confessions", json={"text": "I am proud of how far I have come.", "category": "Life"})
    assert response.status_code == 201
    confession_id = response.json()["id"]
    assert response.json()["status"] == "PENDING"
    assert client.get("/confessions").json() == []

    pending = client.get("/admin/confessions", headers=admin_headers())
    assert pending.status_code == 200
    assert len(pending.json()) == 1

    approved = client.post(
        f"/admin/confessions/{confession_id}/approve",
        headers=admin_headers(),
        json={"checklist_confirmed": True},
    )
    assert approved.status_code == 200
    feed = client.get("/confessions")
    assert feed.status_code == 200
    assert len(feed.json()) == 1
    assert feed.json()[0]["text"] == "I am proud of how far I have come."
    assert client.get("/admin/confessions", headers=admin_headers()).json() == []

    report = client.post(
        f"/confessions/{confession_id}/report",
        json={"reason": "inappropriate"},
    )
    assert report.status_code == 201
    reports = client.get("/admin/reports", headers=admin_headers())
    assert reports.status_code == 200
    assert len(reports.json()) == 1
    report_id = reports.json()[0]["id"]
    resolution = client.post(
        f"/admin/reports/{report_id}/resolve",
        headers=admin_headers(),
        json={"remove_confession": True},
    )
    assert resolution.status_code == 204
    assert client.get("/confessions").json() == []
    assert client.get("/admin/reports", headers=admin_headers()).json() == []


def test_rejected_confession_stays_hidden_and_cannot_be_reported(client: TestClient) -> None:
    submitted = client.post(
        "/confessions",
        json={"text": "I have been keeping a small secret.", "category": "Secrets"},
    )
    confession_id = submitted.json()["id"]
    rejected = client.post(
        f"/admin/confessions/{confession_id}/reject",
        headers=admin_headers(),
    )
    assert rejected.status_code == 204
    assert client.get("/confessions").json() == []
    assert client.post(
        f"/confessions/{confession_id}/report",
        json={"reason": "other"},
    ).status_code == 404


def test_admin_authentication_and_moderation_confirmation_are_required(client: TestClient) -> None:
    assert client.get("/admin/confessions").status_code == 401
    assert client.get("/admin/confessions", headers=admin_headers(password="wrong-password")).status_code == 401

    submitted = client.post(
        "/confessions",
        json={"text": "I am learning to trust myself.", "category": "Life"},
    )
    failed_approval = client.post(
        f"/admin/confessions/{submitted.json()['id']}/approve",
        headers=admin_headers(),
        json={"checklist_confirmed": False},
    )
    assert failed_approval.status_code == 422
    assert client.get("/confessions").json() == []


def test_invalid_or_contact_detail_submissions_are_rejected(client: TestClient) -> None:
    assert client.post("/confessions", json={"text": "short", "category": "Life"}).status_code == 422
    assert client.post(
        "/confessions",
        json={"text": "Please contact me at hello@example.com about this.", "category": "Life"},
    ).status_code == 422
    assert client.post(
        "/confessions",
        json={"text": "This has an invalid category.", "category": "Politics"},
    ).status_code == 422
    assert client.post(
        "/confessions",
        json={"text": "x" * 501, "category": "Life"},
    ).status_code == 422


def test_feed_filters_search_only_approved_confessions(client: TestClient) -> None:
    for text, category in (
        ("I made a wonderful new friend this year.", "Friendship"),
        ("I have a secret about my favorite book.", "Secrets"),
    ):
        submitted = client.post("/confessions", json={"text": text, "category": category})
        client.post(
            f"/admin/confessions/{submitted.json()['id']}/approve",
            headers=admin_headers(),
            json={"checklist_confirmed": True},
        )
    response = client.get("/confessions?category=Friendship&search=friend")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["category"] == "Friendship"


def test_rate_limiter_stops_repeated_requests() -> None:
    from fastapi import HTTPException

    limiter = SlidingWindowRateLimiter(max_clients=1)
    limiter.check("submit:test", limit=1, window_seconds=60)
    with pytest.raises(HTTPException) as error:
        limiter.check("submit:test", limit=1, window_seconds=60)
    assert error.value.status_code == 429
