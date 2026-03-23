import pytest

from helpers import call_api


@pytest.mark.parametrize(
	"path",
	[
		"/admin/users",
		"/admin/carts",
		"/admin/orders",
		"/admin/products",
		"/admin/coupons",
		"/admin/tickets",
		"/admin/addresses",
	],
)
def test_admin_list_endpoints_return_lists(session, base_url, admin_header, path):
	r = call_api(session, base_url, "get", path, headers=admin_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, list)


def test_admin_users_list_contains_expected_fields(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/users", headers=admin_header)
	assert r.status_code == 200
	users = r.json()
	assert isinstance(users, list)
	assert len(users) > 0

	user = users[0]
	assert "user_id" in user
	assert "name" in user
	assert "email" in user
	assert "phone" in user
	assert "wallet_balance" in user
	assert "loyalty_points" in user


def test_admin_user_by_id_matches_users_list(session, base_url, admin_header):
	users_resp = call_api(session, base_url, "get", "/admin/users", headers=admin_header)
	assert users_resp.status_code == 200
	users = users_resp.json()
	assert isinstance(users, list)
	assert len(users) > 0

	sample_user = users[0]
	uid = sample_user["user_id"]

	user_resp = call_api(session, base_url, "get", f"/admin/users/{uid}", headers=admin_header)
	assert user_resp.status_code == 200
	user = user_resp.json()
	assert user["user_id"] == sample_user["user_id"]
	assert user["name"] == sample_user["name"]
	assert user["email"] == sample_user["email"]
	assert user["phone"] == sample_user["phone"]


def test_admin_user_by_id_nonexistent_returns_404(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/users/99999999", headers=admin_header)
	assert r.status_code == 404

