import pytest
from helpers import call_api, get_error_message


def _get_user_from_admin_users(session, base_url, admin_header, user_id):
    r = call_api(session, base_url, "get", "/admin/users", headers=admin_header)
    assert r.status_code == 200
    users = r.json()
    assert isinstance(users, list)

    for user in users:
        if user.get("user_id") == user_id:
            return user
    return None



def test_get_profile_success(session, base_url, user_header, admin_header):
    r = call_api(session, base_url, "get", "/profile", headers=user_header)
    assert r.status_code == 200
    data = r.json()
    assert "user_id" in data
    assert "name" in data
    assert "phone" in data
    assert str(data["user_id"]) == user_header["X-User-ID"]

    admin_user = _get_user_from_admin_users(session, base_url, admin_header, data["user_id"])
    assert admin_user is not None
    assert data["user_id"] == admin_user["user_id"]
    assert data["name"] == admin_user["name"]
    assert data["phone"] == admin_user["phone"]


def test_nonexistent_user_id_returns_404_user_not_found(session, base_url, roll_header):
    headers = {**roll_header, "X-User-ID": "999999"}  # integer but likely absent
    r = call_api(session, base_url, "get", "/profile", headers=headers)

    assert r.status_code == 404
    assert get_error_message(r.json()) == "User not found"


def test_non_integer_user_id_returns_validation_error(session, base_url, roll_header):
    # Not an integer
    headers = {**roll_header, "X-User-ID": "abc"}
    r = call_api(session, base_url, "get", "/profile", headers=headers)

    assert r.status_code == 400
    data = r.json()
    expected = "X-User-ID must be a valid positive integer"
    assert data.get("error") == expected

def test_put_profile_success_updates_name_and_phone(
    session, base_url, user_header, admin_header, restore_profile
):
    payload = {
        "name": "Valid User Name",
        "phone": "9876543210",
    }

    r = call_api(session, base_url, "put", "/profile", headers=user_header, json=payload)
    assert r.status_code == 200

    after = call_api(session, base_url, "get", "/profile", headers=user_header)
    assert after.status_code == 200
    data = after.json()

    assert data["name"] == payload["name"]
    assert data["phone"] == payload["phone"]

    admin_user = _get_user_from_admin_users(session, base_url, admin_header, data["user_id"])
    assert admin_user is not None
    assert admin_user["name"] == payload["name"]
    assert admin_user["phone"] == payload["phone"]


@pytest.mark.parametrize(
    "bad_name",
    [
        "A",          # length 1 (too short)
        "X" * 51,     # length 51 (too long)
        "",           # empty
    ],
)
def test_put_profile_invalid_name_returns_400(session, base_url, user_header, bad_name, restore_profile):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": bad_name, "phone": "9876543210"},
    )

    assert r.status_code == 400


@pytest.mark.parametrize(
    "bad_phone",
    [
        "123456789",     # 9 digits
        "12345678901",   # 11 digits
        "12345abcde",    # non-digit chars
        "abcdefghij",    # all letters
        "",              # empty
    ],
)
def test_put_profile_invalid_phone_returns_400(session, base_url, user_header, bad_phone, restore_profile):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": "Valid Name", "phone": bad_phone},
    )

    assert r.status_code == 400


@pytest.mark.parametrize(
    "valid_name",
    [
        "Ab",       # min boundary = 2
        "X" * 50,   # max boundary = 50
    ],
)
def test_put_profile_name_boundaries_are_valid(
    session, base_url, user_header, valid_name, restore_profile
):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": valid_name, "phone": "9876543210"},
    )
    assert r.status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"phone": "9876543210"},
        {"name": "Valid Name"},
        {},
    ],
)
def test_put_profile_missing_required_fields_returns_400(
    session, base_url, user_header, payload, restore_profile
):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400


@pytest.mark.parametrize("bad_name", [123, 12.5, True, ["name"], {"name": "Alice"}, None])
def test_put_profile_wrong_name_type_returns_400(
    session, base_url, user_header, bad_name, restore_profile
):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": bad_name, "phone": "9876543210"},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("bad_phone", [1234567890, 12.5, True, ["1234567890"], {"phone": "x"}, None])
def test_put_profile_wrong_phone_type_returns_400(
    session, base_url, user_header, bad_phone, restore_profile
):
    r = call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": "Valid Name", "phone": bad_phone},
    )
    assert r.status_code == 400
