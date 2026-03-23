import pytest

from helpers import call_api


def _clear_cart(session, base_url, user_header):
    r = call_api(session, base_url, "delete", "/cart/clear", headers=user_header)
    assert r.status_code in {200, 204}


def _get_products(session, base_url, user_header):
    r = call_api(session, base_url, "get", "/products", headers=user_header)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    return data


def _add_product(session, base_url, user_header, product_id, quantity):
    r = call_api(
        session,
        base_url,
        "post",
        "/cart/add",
        headers=user_header,
        json={"product_id": product_id, "quantity": quantity},
    )
    return r


def _get_admin_order_by_id(session, base_url, admin_header, order_id):
    r = call_api(session, base_url, "get", "/admin/orders", headers=admin_header)
    assert r.status_code == 200
    for order in r.json():
        if order.get("order_id") == order_id:
            return order
    return None


def _admin_cart_for_user(session, base_url, admin_header, user_id):
    r = call_api(session, base_url, "get", "/admin/carts", headers=admin_header)
    assert r.status_code == 200
    for cart in r.json():
        if cart.get("user_id") == user_id:
            return cart
    return None


def _current_user_id(user_header):
    return int(user_header["X-User-ID"])


@pytest.fixture(autouse=True)
def clean_cart(session, base_url, user_header):
    _clear_cart(session, base_url, user_header)
    yield
    _clear_cart(session, base_url, user_header)


@pytest.mark.parametrize("method", ["COD", "WALLET", "CARD"])
def test_checkout_valid_payment_methods_return_success(
    session, base_url, user_header, admin_header, method
):
    products = _get_products(session, base_url, user_header)
    if not products:
        pytest.skip("No products available")

    add = _add_product(session, base_url, user_header, products[0]["product_id"], 1)
    if add.status_code not in {200, 201}:
        pytest.skip("Could not add product for checkout setup")

    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": method},
    )
    assert r.status_code == 200
    data = r.json()
    assert "order_id" in data
    assert "total_amount" in data
    assert "gst_amount" in data
    assert "payment_status" in data
    assert "order_status" in data

    admin_order = _get_admin_order_by_id(session, base_url, admin_header, data["order_id"])
    assert admin_order is not None
    assert admin_order["total_amount"] == data["total_amount"]

    if method == "CARD":
        assert data["payment_status"] == "PAID"
    else:
        assert data["payment_status"] == "PENDING"


def test_checkout_invalid_payment_method_returns_400(session, base_url, user_header):
    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": "UPI"},
    )
    assert r.status_code == 400


def test_checkout_empty_cart_returns_400(session, base_url, user_header):
    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": "CARD"},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("payload", [{}, {"method": "CARD"}])
def test_checkout_missing_fields_returns_400(session, base_url, user_header, payload):
    r = call_api(session, base_url, "post", "/checkout", headers=user_header, json=payload)
    assert r.status_code == 400


@pytest.mark.parametrize("bad_method", [123, ["CARD"], {"m": "CARD"}, None, True])
def test_checkout_wrong_data_type_returns_400(session, base_url, user_header, bad_method):
    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": bad_method},
    )
    assert r.status_code == 400


def test_checkout_clears_cart_after_success(session, base_url, user_header, admin_header):
    products = _get_products(session, base_url, user_header)
    if not products:
        pytest.skip("No products available")

    add = _add_product(session, base_url, user_header, products[0]["product_id"], 1)
    if add.status_code not in {200, 201}:
        pytest.skip("Could not add product for checkout setup")

    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": "CARD"},
    )
    assert r.status_code == 200

    admin_cart = _admin_cart_for_user(
        session, base_url, admin_header, _current_user_id(user_header)
    )
    assert admin_cart is not None
    assert admin_cart["items"] == []


def test_checkout_cod_above_limit_returns_400_if_setup_possible(session, base_url, user_header):
    # Try to construct a cart expected to exceed COD limit (>5000) using one high-price item.
    products = sorted(_get_products(session, base_url, user_header), key=lambda p: p["price"], reverse=True)
    if not products:
        pytest.skip("No products available")

    selected = None
    qty = None
    for p in products:
        if p.get("stock_quantity", 0) <= 0:
            continue
        needed = int(5001 // max(1, p["price"]) + 1)
        if needed <= p.get("stock_quantity", 0):
            selected = p
            qty = needed
            break

    if selected is None:
        pytest.skip("Could not build COD > 5000 setup with available stock")

    add = _add_product(session, base_url, user_header, selected["product_id"], qty)
    if add.status_code not in {200, 201}:
        pytest.skip("Failed to add setup product for COD limit test")

    r = call_api(
        session,
        base_url,
        "post",
        "/checkout",
        headers=user_header,
        json={"payment_method": "COD"},
    )
    assert r.status_code == 400
