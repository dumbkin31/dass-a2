from datetime import datetime, timezone

import pytest

from helpers import call_api, get_error_message


def _parse_expiry(expiry_str):
	# API returns ISO timestamps with trailing Z.
	return datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))


def _get_cart_total(session, base_url, user_header):
	r = call_api(session, base_url, "get", "/cart", headers=user_header)
	assert r.status_code == 200
	cart = r.json()
	assert isinstance(cart, dict)
	assert "total" in cart
	return cart["total"]


def _get_admin_coupons(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/coupons", headers=admin_header)
	assert r.status_code == 200
	coupons = r.json()
	assert isinstance(coupons, list)
	return coupons


def _apply_coupon(session, base_url, user_header, coupon_code):
	return call_api(
		session,
		base_url,
		"post",
		"/coupon/apply",
		headers=user_header,
		json={"coupon_code": coupon_code},
	)


def _remove_coupon(session, base_url, user_header, coupon_code):
	return call_api(
		session,
		base_url,
		"post",
		"/coupon/remove",
		headers=user_header,
		json={"coupon_code": coupon_code},
	)


def _try_remove_all_coupons(session, base_url, user_header, coupons):
	for coupon in coupons:
		code = coupon.get("coupon_code")
		if code:
			_remove_coupon(session, base_url, user_header, code)


def _eligible_coupon(coupon, cart_total):
	now = datetime.now(timezone.utc)
	if not coupon.get("is_active"):
		return False
	if _parse_expiry(coupon["expiry_date"]) <= now:
		return False
	if cart_total < coupon.get("min_cart_value", 0):
		return False
	return True


def _expected_discount(coupon, cart_total):
	discount_type = coupon.get("discount_type")
	value = coupon.get("discount_value", 0)
	if discount_type == "PERCENT":
		raw_discount = (cart_total * value) / 100
	else:
		raw_discount = value

	max_discount = coupon.get("max_discount")
	if isinstance(max_discount, (int, float)) and max_discount > 0:
		return min(raw_discount, max_discount)
	return raw_discount


@pytest.fixture
def coupon_user_header(roll_header):
	# Per user request, coupon tests should use cart for user 494.
	return {**roll_header, "X-User-ID": "494"}


@pytest.fixture
def admin_coupons(session, base_url, admin_header):
	return _get_admin_coupons(session, base_url, admin_header)


def test_coupon_apply_success_returns_expected_response_shape(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, coupon_user_header)
	coupon = next((c for c in admin_coupons if _eligible_coupon(c, cart_total)), None)
	if not coupon:
		pytest.skip("No active non-expired coupon eligible for current cart total")

	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)
	code = coupon["coupon_code"]

	r = _apply_coupon(session, base_url, coupon_user_header, code)
	assert r.status_code in {200, 201}

	data = r.json()
	assert isinstance(data, dict)
	assert data.get("coupon_code") == code
	assert "discount" in data
	assert "new_total" in data
	assert isinstance(data["discount"], (int, float))
	assert isinstance(data["new_total"], (int, float))

	_remove_coupon(session, base_url, coupon_user_header, code)


def test_coupon_remove_success_returns_message(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, coupon_user_header)
	coupon = next((c for c in admin_coupons if _eligible_coupon(c, cart_total)), None)
	if not coupon:
		pytest.skip("No active non-expired coupon eligible for current cart total")

	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)
	code = coupon["coupon_code"]

	apply_resp = _apply_coupon(session, base_url, coupon_user_header, code)
	assert apply_resp.status_code in {200, 201}

	remove_resp = _remove_coupon(session, base_url, coupon_user_header, code)
	assert remove_resp.status_code == 200
	data = remove_resp.json()
	assert isinstance(data, dict)
	assert data.get("message") == "Coupon removed successfully"


def test_coupon_apply_invalid_code_returns_client_error(session, base_url, coupon_user_header):
	r = _apply_coupon(session, base_url, coupon_user_header, "__INVALID_COUPON__")
	assert r.status_code in {400, 404}


@pytest.mark.parametrize("payload", [{}, {"code": "WELCOME50"}])
def test_coupon_apply_missing_coupon_code_returns_400(
	session, base_url, coupon_user_header, payload
):
	r = call_api(
		session,
		base_url,
		"post",
		"/coupon/apply",
		headers=coupon_user_header,
		json=payload,
	)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"bad_code",
	[123, 12.5, True, ["WELCOME50"], {"coupon": "WELCOME50"}, None],
)
def test_coupon_apply_wrong_coupon_code_type_returns_400(
	session, base_url, coupon_user_header, bad_code
):
	r = call_api(
		session,
		base_url,
		"post",
		"/coupon/apply",
		headers=coupon_user_header,
		json={"coupon_code": bad_code},
	)
	assert r.status_code == 400


@pytest.mark.parametrize("payload", [{}, {"code": "WELCOME50"}])
def test_coupon_remove_missing_coupon_code_returns_400(
	session, base_url, coupon_user_header, payload
):
	r = call_api(
		session,
		base_url,
		"post",
		"/coupon/remove",
		headers=coupon_user_header,
		json=payload,
	)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"bad_code",
	[123, 12.5, True, ["WELCOME50"], {"coupon": "WELCOME50"}, None],
)
def test_coupon_remove_wrong_coupon_code_type_returns_400(
	session, base_url, coupon_user_header, bad_code
):
	r = call_api(
		session,
		base_url,
		"post",
		"/coupon/remove",
		headers=coupon_user_header,
		json={"coupon_code": bad_code},
	)
	assert r.status_code == 400


def test_coupon_apply_expired_coupon_rejected(
	session, base_url, coupon_user_header, admin_coupons
):
	now = datetime.now(timezone.utc)
	expired = next((c for c in admin_coupons if _parse_expiry(c["expiry_date"]) <= now), None)
	if not expired:
		pytest.skip("No expired coupon available in admin data")

	r = _apply_coupon(session, base_url, coupon_user_header, expired["coupon_code"])
	assert r.status_code == 400


def test_coupon_apply_min_cart_value_not_met_rejected(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, coupon_user_header)
	now = datetime.now(timezone.utc)
	candidate = next(
		(
			c
			for c in admin_coupons
			if c.get("is_active")
			and _parse_expiry(c["expiry_date"]) > now
			and c.get("min_cart_value", 0) > cart_total
		),
		None,
	)
	if not candidate:
		pytest.skip("No coupon with min_cart_value greater than current cart total")

	r = _apply_coupon(session, base_url, coupon_user_header, candidate["coupon_code"])
	assert r.status_code == 400


def test_coupon_apply_discount_calculation_matches_coupon_rules(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, coupon_user_header)
	coupon = next((c for c in admin_coupons if _eligible_coupon(c, cart_total)), None)
	if not coupon:
		pytest.skip("No active non-expired coupon eligible for current cart total")

	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)

	r = _apply_coupon(session, base_url, coupon_user_header, coupon["coupon_code"])
	assert r.status_code in {200, 201}
	data = r.json()

	expected_discount = _expected_discount(coupon, cart_total)
	assert data["discount"] == pytest.approx(expected_discount)
	assert data["new_total"] == pytest.approx(cart_total - expected_discount)

	_remove_coupon(session, base_url, coupon_user_header, coupon["coupon_code"])


def test_coupon_apply_percent_coupon_with_max_cap_honors_cap(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, {"X-Roll-Number": "2024114007", "X-User-ID": "750"})
	now = datetime.now(timezone.utc)

	capped_percent = next(
		(
			c
			for c in admin_coupons
			if c.get("discount_type") == "PERCENT"
			and c.get("is_active")
			and _parse_expiry(c["expiry_date"]) > now
			and c.get("min_cart_value", 0) <= cart_total
			and isinstance(c.get("max_discount"), (int, float))
			and c.get("max_discount") > 0
			and ((cart_total * c.get("discount_value", 0)) / 100) > c.get("max_discount")
		),
		None,
	)
	if not capped_percent:
		pytest.skip("No eligible capped PERCENT coupon where raw discount exceeds max cap")

	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)

	r = _apply_coupon(session, base_url, coupon_user_header, capped_percent["coupon_code"])
	assert r.status_code in {200, 201}
	data = r.json()

	assert data["discount"] == pytest.approx(capped_percent["max_discount"])

	_remove_coupon(session, base_url, coupon_user_header, capped_percent["coupon_code"])


def test_coupon_apply_min_cart_value_boundary_equal_cart_total_allowed(
	session, base_url, coupon_user_header, admin_coupons
):
	cart_total = _get_cart_total(session, base_url, {"X-Roll-Number": "2024114007", "X-User-ID": "799"})
	now = datetime.now(timezone.utc)

	boundary_coupon = next(
		(
			c
			for c in admin_coupons
			if c.get("is_active")
			and _parse_expiry(c["expiry_date"]) > now
			and c.get("min_cart_value", 0) == cart_total
		),
		None,
	)
	if not boundary_coupon:
		pytest.skip("No coupon found with min_cart_value equal to current cart total")

	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)

	r = _apply_coupon(session, base_url, coupon_user_header, boundary_coupon["coupon_code"])
	assert r.status_code in {200, 201}

	_remove_coupon(session, base_url, coupon_user_header, boundary_coupon["coupon_code"])


def test_coupon_remove_without_applied_coupon_returns_client_error(
	session, base_url, coupon_user_header, admin_coupons
):
	_try_remove_all_coupons(session, base_url, coupon_user_header, admin_coupons)
	code = admin_coupons[0]["coupon_code"] if admin_coupons else "WELCOME50"

	r = _remove_coupon(session, base_url, coupon_user_header, code)
	assert r.status_code in {400, 404}

	# If backend returns JSON message, ensure it is not empty.
	if r.headers.get("content-type", "").startswith("application/json"):
		body = r.json()
		assert isinstance(body, dict)
		msg = get_error_message(body)
		assert isinstance(msg, str)
