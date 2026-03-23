import pytest

from helpers import call_api


def _clear_cart(session, base_url, user_header):
	r = call_api(session, base_url, "delete", "/cart/clear", headers=user_header)
	assert r.status_code in {200, 204}


def _apply_coupon(session, base_url, user_header, coupon_code):
	return call_api(
		session,
		base_url,
		"post",
		"/coupon/apply",
		headers=user_header,
		json={"coupon_code": coupon_code},
	)


def _get_products(session, base_url, user_header):
	r = call_api(session, base_url, "get", "/products", headers=user_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, list)
	return data


def _find_product_with_min_stock(session, base_url, user_header, min_stock):
	for product in _get_products(session, base_url, user_header):
		if product.get("is_active") and product.get("stock_quantity", 0) >= min_stock:
			return product
	return None


def _find_two_distinct_products(session, base_url, user_header, min_stock_each):
	eligible = [
		p
		for p in _get_products(session, base_url, user_header)
		if p.get("is_active") and p.get("stock_quantity", 0) >= min_stock_each
	]
	if len(eligible) < 2:
		return None, None
	return eligible[0], eligible[1]


def _get_cart(session, base_url, user_header):
	r = call_api(session, base_url, "get", "/cart", headers=user_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, dict)
	assert "items" in data
	assert "total" in data
	assert isinstance(data["items"], list)
	return data


def _current_user_id(user_header):
	return int(user_header["X-User-ID"])


def _get_admin_carts(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/carts", headers=admin_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, list)
	return data


def _get_admin_cart_for_user(session, base_url, admin_header, user_id):
	for cart in _get_admin_carts(session, base_url, admin_header):
		if cart.get("user_id") == user_id:
			return cart
	return None


def _restore_cart_to_snapshot(session, base_url, user_header, snapshot):
	# Reset current cart, then rebuild original items.
	_clear_cart(session, base_url, user_header)

	for item in snapshot.get("items", []):
		r = call_api(
			session,
			base_url,
			"post",
			"/cart/add",
			headers=user_header,
			json={"product_id": item["product_id"], "quantity": item["quantity"]},
		)
		assert r.status_code in {200, 201}

	# Try to restore original coupon if present. Some coupons may become ineligible,
	# so this is best-effort and does not fail teardown.
	coupon_code = snapshot.get("coupon_code")
	if coupon_code:
		_apply_coupon(session, base_url, user_header, coupon_code)


def _get_cart_item_by_product_id(cart, product_id):
	for item in cart["items"]:
		if item.get("product_id") == product_id:
			return item
	return None


@pytest.fixture(autouse=True)
def user_header(roll_header):
	return {**roll_header, "X-User-ID": "494"}


@pytest.fixture(autouse=True)
def restore_cart_state(session, base_url, user_header, admin_header):
	user_id = _current_user_id(user_header)
	original = _get_admin_cart_for_user(session, base_url, admin_header, user_id)
	if original is None:
		original = {"items": [], "coupon_code": None}
	yield
	_restore_cart_to_snapshot(session, base_url, user_header, original)


def test_get_cart_returns_expected_structure(session, base_url, user_header, admin_header):
	cart = _get_cart(session, base_url, user_header)
	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None

	assert "cart_id" in cart
	assert "items" in cart
	assert "total" in cart
	assert isinstance(cart["cart_id"], int)
	assert isinstance(cart["items"], list)
	assert isinstance(cart["total"], (int, float))

	# Cross-check GET /cart correctness against admin cart snapshot.
	assert cart["cart_id"] == admin_cart["cart_id"]
	assert cart["total"] == admin_cart["total"]
	assert len(cart["items"]) == len(admin_cart["items"])
	
def test_get_cart_returns_expected_subtotals(session, base_url, user_header, admin_header):
	cart = _get_cart(session, base_url, user_header)
	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None

	assert "cart_id" in cart
	assert "items" in cart
	assert "total" in cart
	assert isinstance(cart["cart_id"], int)
	assert isinstance(cart["items"], list)
	assert isinstance(cart["total"], (int, float))

	admin_items_by_pid = {item["product_id"]: item for item in admin_cart["items"]}
	for item in cart["items"]:
		assert item["product_id"] in admin_items_by_pid
		admin_item = admin_items_by_pid[item["product_id"]]
		assert item["name"] == admin_item["name"]
		assert item["quantity"] == admin_item["quantity"]
		assert item["unit_price"] == admin_item["unit_price"]
		assert item["subtotal"] == admin_item["subtotal"]


def test_post_cart_add_valid_quantity_one_succeeds(session, base_url, user_header, admin_header):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=1)
	if not product:
		pytest.skip("No active product with stock >= 1 available")

	before_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	before_qty = 0
	if before_cart:
		before_item = _get_cart_item_by_product_id(before_cart, product["product_id"])
		before_qty = before_item["quantity"] if before_item else 0

	payload = {"product_id": product["product_id"], "quantity": 1}
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code in {200, 201}

	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None
	item = _get_cart_item_by_product_id(admin_cart, product["product_id"])
	assert item is not None
	assert item["quantity"] == before_qty + 1


@pytest.mark.parametrize("quantity", [0, -1])
def test_post_cart_add_quantity_below_one_returns_400(
	session, base_url, user_header, quantity
):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=1)
	if not product:
		pytest.skip("No active product with stock >= 1 available")

	payload = {"product_id": product["product_id"], "quantity": quantity}
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code == 400


def test_post_cart_add_nonexistent_product_returns_404(session, base_url, user_header):
	payload = {"product_id": 99999999, "quantity": 1}
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code == 404


def test_post_cart_add_quantity_more_than_stock_returns_400(
	session, base_url, user_header
):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=1)
	if not product:
		pytest.skip("No active product available")

	too_much_quantity = product["stock_quantity"] + 1
	payload = {"product_id": product["product_id"], "quantity": too_much_quantity}
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code == 400


def test_post_cart_add_same_product_twice_accumulates_quantity(
	session, base_url, user_header, admin_header
):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=3)
	if not product:
		pytest.skip("No active product with stock >= 3 available")

	pid = product["product_id"]
	before_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	before_qty = 0
	if before_cart:
		before_item = _get_cart_item_by_product_id(before_cart, pid)
		before_qty = before_item["quantity"] if before_item else 0

	r1 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": pid, "quantity": 1},
	)
	assert r1.status_code in {200, 201}

	r2 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": pid, "quantity": 2},
	)
	assert r2.status_code in {200, 201}

	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None
	item = _get_cart_item_by_product_id(admin_cart, pid)
	assert item is not None
	assert item["quantity"] == before_qty + 3


@pytest.mark.parametrize(
	"payload",
	[
		{"quantity": 1},
		{"product_id": 1},
		{},
	],
)
def test_post_cart_add_missing_fields_returns_400(session, base_url, user_header, payload):
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"payload",
	[
		{"product_id": "1", "quantity": 1},
		{"product_id": 1, "quantity": "1"},
		{"product_id": 1.5, "quantity": 1},
		{"product_id": 1, "quantity": [1]},
		{"product_id": {"id": 1}, "quantity": 1},
	],
)
def test_post_cart_add_wrong_data_types_return_400(
	session, base_url, user_header, payload
):
	r = call_api(session, base_url, "post", "/cart/add", headers=user_header, json=payload)
	assert r.status_code == 400


@pytest.mark.parametrize("new_quantity", [0, -1])
def test_post_cart_update_quantity_below_one_returns_400(
	session, base_url, user_header, new_quantity
):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=2)
	if not product:
		pytest.skip("No active product with stock >= 2 available")

	add = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": product["product_id"], "quantity": 1},
	)
	assert add.status_code in {200, 201}

	update = call_api(
		session,
		base_url,
		"post",
		"/cart/update",
		headers=user_header,
		json={"product_id": product["product_id"], "quantity": new_quantity},
	)
	assert update.status_code == 400


def test_post_cart_update_valid_quantity_succeeds(session, base_url, user_header, admin_header):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=3)
	if not product:
		pytest.skip("No active product with stock >= 3 available")

	add = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": product["product_id"], "quantity": 1},
	)
	assert add.status_code in {200, 201}

	update = call_api(
		session,
		base_url,
		"post",
		"/cart/update",
		headers=user_header,
		json={"product_id": product["product_id"], "quantity": 2},
	)
	assert update.status_code in {200, 201}

	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None
	item = _get_cart_item_by_product_id(admin_cart, product["product_id"])
	assert item is not None
	assert item["quantity"] == 2


@pytest.mark.parametrize("payload", [{"quantity": 1}, {"product_id": 1}, {}])
def test_post_cart_update_missing_fields_returns_400(
	session, base_url, user_header, payload
):
	r = call_api(
		session,
		base_url,
		"post",
		"/cart/update",
		headers=user_header,
		json=payload,
	)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"payload",
	[
		{"product_id": "1", "quantity": 1},
		{"product_id": 1, "quantity": "2"},
		{"product_id": [1], "quantity": 1},
		{"product_id": 1, "quantity": {"q": 2}},
	],
)
def test_post_cart_update_wrong_data_types_return_400(
	session, base_url, user_header, payload
):
	r = call_api(
		session,
		base_url,
		"post",
		"/cart/update",
		headers=user_header,
		json=payload,
	)
	assert r.status_code == 400


def test_post_cart_remove_nonexistent_item_returns_404(session, base_url, user_header):
	r = call_api(
		session,
		base_url,
		"post",
		"/cart/remove",
		headers=user_header,
		json={"product_id": 99999999},
	)
	assert r.status_code == 404


def test_post_cart_remove_existing_item_succeeds(session, base_url, user_header, admin_header):
	product = _find_product_with_min_stock(session, base_url, user_header, min_stock=1)
	if not product:
		pytest.skip("No active product with stock >= 1 available")

	add = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": product["product_id"], "quantity": 1},
	)
	assert add.status_code in {200, 201}

	remove = call_api(
		session,
		base_url,
		"post",
		"/cart/remove",
		headers=user_header,
		json={"product_id": product["product_id"]},
	)
	assert remove.status_code in {200, 201}

	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None
	assert _get_cart_item_by_product_id(admin_cart, product["product_id"]) is None


@pytest.mark.parametrize("payload", [{}, {"product": 1}])
def test_post_cart_remove_missing_fields_returns_400(
	session, base_url, user_header, payload
):
	r = call_api(
		session,
		base_url,
		"post",
		"/cart/remove",
		headers=user_header,
		json=payload,
	)
	assert r.status_code == 400


@pytest.mark.parametrize("product_id", ["1", 1.2, [1], {"id": 1}])
def test_post_cart_remove_wrong_data_type_returns_400(
	session, base_url, user_header, product_id
):
	r = call_api(
		session,
		base_url,
		"post",
		"/cart/remove",
		headers=user_header,
		json={"product_id": product_id},
	)
	assert r.status_code == 400


def test_delete_cart_clear_empties_cart(session, base_url, user_header, admin_header):
	p1, p2 = _find_two_distinct_products(session, base_url, user_header, min_stock_each=1)
	if not p1 or not p2:
		pytest.skip("Need at least two active products")

	a1 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": p1["product_id"], "quantity": 1},
	)
	a2 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": p2["product_id"], "quantity": 1},
	)
	assert a1.status_code in {200, 201}
	assert a2.status_code in {200, 201}

	clear = call_api(session, base_url, "delete", "/cart/clear", headers=user_header)
	assert clear.status_code in {200, 204}

	admin_cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert admin_cart is not None
	assert admin_cart["items"] == []
	assert admin_cart["total"] == 0


def test_cart_item_subtotal_and_total_are_computed_correctly(
	session, base_url, user_header, admin_header
):
	p1, p2 = _find_two_distinct_products(session, base_url, user_header, min_stock_each=3)
	if not p1 or not p2:
		pytest.skip("Need at least two active products with stock >= 3")

	q1, q2 = 2, 3

	add1 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": p1["product_id"], "quantity": q1},
	)
	add2 = call_api(
		session,
		base_url,
		"post",
		"/cart/add",
		headers=user_header,
		json={"product_id": p2["product_id"], "quantity": q2},
	)
	assert add1.status_code in {200, 201}
	assert add2.status_code in {200, 201}

	cart = _get_admin_cart_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert cart is not None

	assert len(cart["items"]) >= 2
	for item in cart["items"]:
		assert "product_id" in item
		assert "name" in item
		assert "quantity" in item
		assert "unit_price" in item
		assert "subtotal" in item
		assert item["subtotal"] == item["quantity"] * item["unit_price"]

	expected_total = sum(item["subtotal"] for item in cart["items"])
	assert cart["total"] == expected_total

