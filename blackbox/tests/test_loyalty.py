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


def test_get_loyalty_matches_admin_points(session, base_url, user_header, admin_header):
    r = call_api(session, base_url, "get", "/loyalty", headers=user_header)
    assert r.status_code == 200
    data = r.json()
    assert "loyalty_points" in data

    admin_user = _get_admin_user(session, base_url, admin_header, _current_user_id(user_header))
    assert admin_user is not None
    assert data["loyalty_points"] == admin_user["loyalty_points"]


@pytest.mark.parametrize("points", [0, -1])
def test_loyalty_redeem_points_below_one_returns_400(session, base_url, user_header, points):
    r = call_api(
        session,
        base_url,
        "post",
        "/loyalty/redeem",
        headers=user_header,
        json={"points": points},
    )
    assert r.status_code == 400


def test_loyalty_redeem_insufficient_points_returns_400(session, base_url, user_header, admin_header):
    user = _get_admin_user(session, base_url, admin_header, _current_user_id(user_header))
    assert user is not None
    r = call_api(
        session,
        base_url,
        "post",
        "/loyalty/redeem",
        headers=user_header,
        json={"points": user["loyalty_points"] + 1},
    )
    assert r.status_code == 400


def test_loyalty_redeem_valid_deducts_points(session, base_url, user_header, admin_header):
    user = _get_admin_user(session, base_url, admin_header, _current_user_id(user_header))
    assert user is not None
    if user["loyalty_points"] < 1:
        pytest.skip("No redeemable loyalty points")

    before = user["loyalty_points"]
    redeem_points = 1

    r = call_api(
        session,
        base_url,
        "post",
        "/loyalty/redeem",
        headers=user_header,
        json={"points": redeem_points},
    )
    assert r.status_code == 200

    after = _get_admin_user(session, base_url, admin_header, _current_user_id(user_header))
    assert after is not None
    assert after["loyalty_points"] == before - redeem_points


@pytest.mark.parametrize("payload", [{}, {"value": 1}])
def test_loyalty_redeem_missing_fields_returns_400(session, base_url, user_header, payload):
    r = call_api(
        session,
        base_url,
        "post",
        "/loyalty/redeem",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400


@pytest.mark.parametrize("bad_points", ["1", [1], {"points": 1}, None, True])
def test_loyalty_redeem_wrong_data_type_returns_400(session, base_url, user_header, bad_points):
    r = call_api(
        session,
        base_url,
        "post",
        "/loyalty/redeem",
        headers=user_header,
        json={"points": bad_points},
    )
    assert r.status_code == 400
