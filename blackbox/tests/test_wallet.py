import pytest

from helpers import call_api


def _get_admin_user(session, base_url, admin_header, user_id):
    r = call_api(session, base_url, "get", "/admin/users", headers=admin_header)
    assert r.status_code == 200
    users = r.json()
    assert isinstance(users, list)
    for user in users:
        if user.get("user_id") == user_id:
            return user
    return None


def _current_user_id(user_header):
    return int(user_header["X-User-ID"])


def test_get_wallet_matches_admin_balance(session, base_url, user_header, admin_header):
    r = call_api(session, base_url, "get", "/wallet", headers=user_header)
    assert r.status_code == 200
    data = r.json()
    assert "wallet_balance" in data

    admin_user = _get_admin_user(session, base_url, admin_header, _current_user_id(user_header))
    assert admin_user is not None
    assert data["wallet_balance"] == admin_user["wallet_balance"]


@pytest.mark.parametrize("amount", [0, -1, 100001])
def test_wallet_add_invalid_amount_returns_400(session, base_url, user_header, amount):
    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/add",
        headers=user_header,
        json={"amount": amount},
    )
    assert r.status_code == 400


def test_wallet_add_valid_updates_admin_balance(session, base_url, user_header, admin_header):
    uid = _current_user_id(user_header)
    before = _get_admin_user(session, base_url, admin_header, uid)
    assert before is not None
    before_balance = before["wallet_balance"]

    add_amount = 1
    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/add",
        headers=user_header,
        json={"amount": add_amount},
    )
    assert r.status_code == 200
    body = r.json()
    assert "wallet_balance" in body

    after = _get_admin_user(session, base_url, admin_header, uid)
    assert after is not None
    assert after["wallet_balance"] == pytest.approx(before_balance + add_amount)


@pytest.mark.parametrize("payload", [{}, {"value": 10}])
def test_wallet_add_missing_fields_returns_400(session, base_url, user_header, payload):
    r = call_api(session, base_url, "post", "/wallet/add", headers=user_header, json=payload)
    assert r.status_code == 400


@pytest.mark.parametrize("bad_amount", ["10", [10], {"amount": 10}, None, True])
def test_wallet_add_wrong_data_type_returns_400(session, base_url, user_header, bad_amount):
    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/add",
        headers=user_header,
        json={"amount": bad_amount},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("amount", [0, -1])
def test_wallet_pay_invalid_amount_returns_400(session, base_url, user_header, amount):
    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/pay",
        headers=user_header,
        json={"amount": amount},
    )
    assert r.status_code == 400


def test_wallet_pay_insufficient_balance_returns_400(session, base_url, user_header, admin_header):
    uid = _current_user_id(user_header)
    admin_user = _get_admin_user(session, base_url, admin_header, uid)
    assert admin_user is not None
    too_much = admin_user["wallet_balance"] + 1

    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/pay",
        headers=user_header,
        json={"amount": too_much},
    )
    assert r.status_code == 400


def test_wallet_pay_valid_deducts_exact_amount(session, base_url, user_header, admin_header):
    uid = _current_user_id(user_header)
    before = _get_admin_user(session, base_url, admin_header, uid)
    assert before is not None

    pay_amount = 1
    if before["wallet_balance"] < pay_amount:
        topup = call_api(
            session,
            base_url,
            "post",
            "/wallet/add",
            headers=user_header,
            json={"amount": pay_amount},
        )
        assert topup.status_code == 200
        before = _get_admin_user(session, base_url, admin_header, uid)

    start_balance = before["wallet_balance"]

    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/pay",
        headers=user_header,
        json={"amount": pay_amount},
    )
    assert r.status_code == 200

    after = _get_admin_user(session, base_url, admin_header, uid)
    assert after is not None
    assert after["wallet_balance"] == pytest.approx(start_balance - pay_amount)


@pytest.mark.parametrize("payload", [{}, {"value": 10}])
def test_wallet_pay_missing_fields_returns_400(session, base_url, user_header, payload):
    r = call_api(session, base_url, "post", "/wallet/pay", headers=user_header, json=payload)
    assert r.status_code == 400


@pytest.mark.parametrize("bad_amount", ["10", [10], {"amount": 10}, None, True])
def test_wallet_pay_wrong_data_type_returns_400(session, base_url, user_header, bad_amount):
    r = call_api(
        session,
        base_url,
        "post",
        "/wallet/pay",
        headers=user_header,
        json={"amount": bad_amount},
    )
    assert r.status_code == 400
