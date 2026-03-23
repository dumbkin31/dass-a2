# 2024114007/blackbox/tests/test_common_headers.py
import pytest
from helpers import call_api, get_error_message

# Keep these as "safe" requests that don't mutate server state
USER_SCOPED_CASES = [
    ("get", "/profile", None),
    ("get", "/addresses", None),
    ("get", "/wallet", None),
    ("get", "/loyalty", None),
    ("get", "/orders", None),
]

ADMIN_CASES = [
    ("get", "/admin/users", None),
    ("get", "/admin/carts", None),
    ("get", "/admin/orders", None),
    ("get", "/admin/products", None),
    ("get", "/admin/coupons", None),
    ("get", "/admin/tickets", None),
    ("get", "/admin/addresses", None),
]


@pytest.mark.parametrize("method,path,payload", USER_SCOPED_CASES + ADMIN_CASES)
def test_missing_roll_number_returns_401(session, base_url, method, path, payload):
    # user endpoints still include X-User-ID so only roll-number is missing
    headers = {"X-User-ID": "1"} if path.startswith("/admin/") is False else {}
    r = call_api(session, base_url, method, path, headers=headers, json=payload)
    assert r.status_code == 401


@pytest.mark.parametrize("method,path,payload", USER_SCOPED_CASES + ADMIN_CASES)
def test_invalid_roll_number_returns_400(session, base_url, method, path, payload):
    headers = {"X-Roll-Number": "abc"}
    if not path.startswith("/admin/"):
        headers["X-User-ID"] = "1"
    r = call_api(session, base_url, method, path, headers=headers, json=payload)
    assert r.status_code == 400


@pytest.mark.parametrize("method,path,payload", USER_SCOPED_CASES)
def test_missing_user_id_returns_400(session, base_url, roll_header, method, path, payload):
    r = call_api(session, base_url, method, path, headers=roll_header, json=payload)
    assert r.status_code == 400


@pytest.mark.parametrize("method,path,payload", USER_SCOPED_CASES)
def test_non_integer_user_id_returns_400_with_message(session, base_url, roll_header, method, path, payload):
    headers = {**roll_header, "X-User-ID": "abc"}
    r = call_api(session, base_url, method, path, headers=headers, json=payload)
    assert r.status_code == 400
    msg = get_error_message(r.json())
    assert msg == "X-User-ID must be a valid positive integer"