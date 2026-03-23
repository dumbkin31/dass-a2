import time

import pytest

from helpers import call_api


def _current_user_id(user_header):
    return int(user_header["X-User-ID"])


def _get_admin_ticket_by_id(session, base_url, admin_header, ticket_id):
    r = call_api(session, base_url, "get", "/admin/tickets", headers=admin_header)
    assert r.status_code == 200
    tickets = r.json()
    assert isinstance(tickets, list)
    for ticket in tickets:
        if ticket.get("ticket_id") == ticket_id:
            return ticket
    return None


def _create_ticket(session, base_url, user_header):
    uniq = str(int(time.time() * 1000))
    payload = {
        "subject": f"Need help {uniq}",
        "message": f"Support request {uniq}",
    }
    r = call_api(
        session,
        base_url,
        "post",
        "/support/ticket",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 200
    data = r.json()
    return data["ticket_id"], payload


def test_get_support_tickets_matches_admin_for_user(session, base_url, user_header, admin_header):
    r = call_api(session, base_url, "get", "/support/tickets", headers=user_header)
    assert r.status_code == 200
    tickets = r.json()
    assert isinstance(tickets, list)

    admin_resp = call_api(session, base_url, "get", "/admin/tickets", headers=admin_header)
    assert admin_resp.status_code == 200
    admin_tickets = [
        t for t in admin_resp.json() if t.get("user_id") == _current_user_id(user_header)
    ]
    admin_by_id = {t["ticket_id"]: t for t in admin_tickets}

    assert len(tickets) == len(admin_tickets)
    for t in tickets:
        assert "ticket_id" in t
        assert "status" in t
        assert "subject" in t
        assert t["ticket_id"] in admin_by_id
        assert t["status"] == admin_by_id[t["ticket_id"]]["status"]
        assert t["subject"] == admin_by_id[t["ticket_id"]]["subject"]


def test_post_support_ticket_success_persists_in_admin(session, base_url, user_header, admin_header):
    tid, payload = _create_ticket(session, base_url, user_header)

    admin_ticket = _get_admin_ticket_by_id(session, base_url, admin_header, tid)
    assert admin_ticket is not None
    assert admin_ticket["user_id"] == _current_user_id(user_header)
    assert admin_ticket["status"] == "OPEN"
    assert admin_ticket["subject"] == payload["subject"]
    assert admin_ticket["message"] == payload["message"]


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "hello world"},
        {"subject": "Need help"},
        {},
    ],
)
def test_post_support_ticket_missing_fields_returns_400(session, base_url, user_header, payload):
    r = call_api(
        session,
        base_url,
        "post",
        "/support/ticket",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"subject": 10, "message": "hello"},
        {"subject": "Need help", "message": ["x"]},
        {"subject": True, "message": "hello"},
    ],
)
def test_post_support_ticket_wrong_types_return_400(session, base_url, user_header, payload):
    r = call_api(
        session,
        base_url,
        "post",
        "/support/ticket",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "subject,message",
    [
        ("abcd", "ok"),
        ("A" * 101, "ok"),
        ("Valid subject", ""),
        ("Valid subject", "X" * 501),
    ],
)
def test_post_support_ticket_boundary_violations_return_400(
    session, base_url, user_header, subject, message
):
    r = call_api(
        session,
        base_url,
        "post",
        "/support/ticket",
        headers=user_header,
        json={"subject": subject, "message": message},
    )
    assert r.status_code == 400


def test_put_support_ticket_open_to_in_progress_success(session, base_url, user_header, admin_header):
    tid, _ = _create_ticket(session, base_url, user_header)

    r = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={"status": "IN_PROGRESS"},
    )
    assert r.status_code == 200

    admin_ticket = _get_admin_ticket_by_id(session, base_url, admin_header, tid)
    assert admin_ticket is not None
    assert admin_ticket["status"] == "IN_PROGRESS"


def test_put_support_ticket_in_progress_to_closed_success(
    session, base_url, user_header, admin_header
):
    tid, _ = _create_ticket(session, base_url, user_header)
    first = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={"status": "IN_PROGRESS"},
    )
    assert first.status_code == 200

    second = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={"status": "CLOSED"},
    )
    assert second.status_code == 200

    admin_ticket = _get_admin_ticket_by_id(session, base_url, admin_header, tid)
    assert admin_ticket is not None
    assert admin_ticket["status"] == "CLOSED"


def test_put_support_ticket_invalid_transition_returns_400(session, base_url, user_header):
    tid, _ = _create_ticket(session, base_url, user_header)

    r = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={"status": "CLOSED"},
    )
    assert r.status_code == 400


def test_put_support_ticket_missing_fields_returns_400(session, base_url, user_header):
    tid, _ = _create_ticket(session, base_url, user_header)

    r = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("bad_status", [123, ["OPEN"], {"status": "OPEN"}, None])
def test_put_support_ticket_wrong_status_type_returns_400(
    session, base_url, user_header, bad_status
):
    tid, _ = _create_ticket(session, base_url, user_header)

    r = call_api(
        session,
        base_url,
        "put",
        f"/support/tickets/{tid}",
        headers=user_header,
        json={"status": bad_status},
    )
    assert r.status_code == 400


def test_put_support_ticket_nonexistent_returns_404(session, base_url, user_header):
    r = call_api(
        session,
        base_url,
        "put",
        "/support/tickets/99999999",
        headers=user_header,
        json={"status": "IN_PROGRESS"},
    )
    assert r.status_code == 404
