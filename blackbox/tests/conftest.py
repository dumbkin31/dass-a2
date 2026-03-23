# integration/tests/conftest.py
import pytest
import requests

from helpers import call_api

BASE_URL = "http://localhost:8080/api/v1"

@pytest.fixture
def base_url():
    return BASE_URL

@pytest.fixture
def roll_header():
    # Required for all requests per QuickCart docs
    return {"X-Roll-Number": "2024114007"}

@pytest.fixture
def user_header(roll_header):
    # Required for user-scoped endpoints
    return {**roll_header, "X-User-ID": "1"}

@pytest.fixture
def admin_header(roll_header):
    return roll_header

@pytest.fixture
def session():
    s = requests.Session()
    yield s
    s.close()

@pytest.fixture
def restore_profile(session, base_url, user_header):
    before = call_api(session, base_url, "get", "/profile", headers=user_header)
    assert before.status_code == 200
    original = before.json()

    yield original  # test runs here

    call_api(
        session,
        base_url,
        "put",
        "/profile",
        headers=user_header,
        json={"name": original["name"], "phone": original["phone"]},
    )
