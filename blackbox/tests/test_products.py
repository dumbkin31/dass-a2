import pytest

from helpers import call_api


def _assert_product_shape(product):
	assert isinstance(product, dict)
	assert "product_id" in product
	assert "name" in product
	assert "category" in product
	assert "price" in product
	assert "stock_quantity" in product
	assert "is_active" in product

	assert isinstance(product["product_id"], int)
	assert isinstance(product["name"], str)
	assert isinstance(product["category"], str)
	assert isinstance(product["price"], (int, float))
	assert isinstance(product["stock_quantity"], int)
	assert isinstance(product["is_active"], bool)


def _get_products(session, base_url, user_header, query=""):
	path = "/products"
	if query:
		path = f"{path}?{query}"
	response = call_api(session, base_url, "get", path, headers=user_header)
	assert response.status_code == 200
	data = response.json()
	assert isinstance(data, list)
	return data


def _get_admin_products(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/products", headers=admin_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, list)
	return data


def test_get_products_success_returns_active_products_with_expected_shape(
	session, base_url, user_header, admin_header
):
	products = _get_products(session, base_url, user_header)
	admin_products = _get_admin_products(session, base_url, admin_header)
	admin_by_id = {p["product_id"]: p for p in admin_products}
	assert len(products) > 0

	for product in products:
		_assert_product_shape(product)
		assert product["is_active"] is True
		assert product["product_id"] in admin_by_id

		admin_product = admin_by_id[product["product_id"]]
		assert admin_product["is_active"] is True
		assert product["name"] == admin_product["name"]
		assert product["category"] == admin_product["category"]
		assert product["price"] == admin_product["price"]
		assert product["stock_quantity"] == admin_product["stock_quantity"]


def test_get_products_excludes_inactive_products_using_admin_reference(
	session, base_url, user_header, admin_header
):
	products = _get_products(session, base_url, user_header)
	admin_products = _get_admin_products(session, base_url, admin_header)
	inactive_ids = {p["product_id"] for p in admin_products if p.get("is_active") is False}

	assert all(p["product_id"] not in inactive_ids for p in products)


def test_get_products_ids_are_unique_and_prices_are_non_negative(
	session, base_url, user_header
):
	products = _get_products(session, base_url, user_header)
	ids = [p["product_id"] for p in products]
	prices = [p["price"] for p in products]

	assert len(ids) == len(set(ids))
	assert all(price >= 0 for price in prices)


def test_get_product_by_id_success_matches_listed_product_exact_price(
	session, base_url, user_header, admin_header
):
	products = _get_products(session, base_url, user_header)
	first = products[0]
	admin_products = _get_admin_products(session, base_url, admin_header)
	admin_by_id = {p["product_id"]: p for p in admin_products}

	r = call_api(
		session,
		base_url,
		"get",
		f"/products/{first['product_id']}",
		headers=user_header,
	)
	assert r.status_code == 200
	detail = r.json()
	_assert_product_shape(detail)

	assert detail["product_id"] == first["product_id"]
	assert detail["name"] == first["name"]
	assert detail["category"] == first["category"]
	assert detail["price"] == first["price"]

	assert detail["product_id"] in admin_by_id
	admin_product = admin_by_id[detail["product_id"]]
	assert detail["name"] == admin_product["name"]
	assert detail["category"] == admin_product["category"]
	assert detail["price"] == admin_product["price"]
	assert detail["stock_quantity"] == admin_product["stock_quantity"]
	assert detail["is_active"] == admin_product["is_active"]


def test_get_product_by_id_nonexistent_returns_404(session, base_url, user_header):
	r = call_api(session, base_url, "get", "/products/99999999", headers=user_header)
	assert r.status_code == 404


def test_get_product_by_id_non_integer_returns_client_error(
	session, base_url, user_header
):
	r = call_api(session, base_url, "get", "/products/abc", headers=user_header)
	assert r.status_code in {400, 404}


def test_get_products_filter_by_category_returns_only_that_category(
	session, base_url, user_header
):
	all_products = _get_products(session, base_url, user_header)
	sample_category = all_products[0]["category"]

	filtered = _get_products(session, base_url, user_header, query=f"category={sample_category}")

	for product in filtered:
		_assert_product_shape(product)
		assert product["category"] == sample_category


def test_get_products_filter_by_unknown_category_returns_empty_or_valid_subset(
	session, base_url, user_header
):
	filtered = _get_products(
		session,
		base_url,
		user_header,
		query="category=__definitely_unknown_category__",
	)
	assert filtered == []


def test_get_products_search_by_name_returns_name_matches(session, base_url, user_header):
	all_products = _get_products(session, base_url, user_header)
	sample_name = all_products[0]["name"]
	token = sample_name.split()[0]

	searched = _get_products(session, base_url, user_header, query=f"search={token}")
	assert len(searched) > 0

	for product in searched:
		_assert_product_shape(product)
		assert token.lower() in product["name"].lower()


def test_get_products_search_unknown_term_returns_empty_list(
	session, base_url, user_header
):
	searched = _get_products(
		session,
		base_url,
		user_header,
		query="search=__no_such_product_term_xyz__",
	)
	assert searched == []


@pytest.mark.parametrize(
	"query,reverse",
	[
		("sort=price_asc", False),
		("sort=price_desc", True),
	],
)
def test_get_products_sort_by_price_orders_correctly(
	session, base_url, user_header, query, reverse
):
	products = _get_products(session, base_url, user_header, query=query)
	prices = [p["price"] for p in products]
	assert prices == sorted(prices, reverse=reverse)


def test_get_products_sort_invalid_value_keeps_response_valid(
	session, base_url, user_header
):
	products = _get_products(session, base_url, user_header, query="sort=invalid_sort")
	for product in products:
		_assert_product_shape(product)

