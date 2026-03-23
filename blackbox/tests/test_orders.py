import pytest

from helpers import call_api


def _current_user_id(user_header):
    return int(user_header["X-User-ID"])


def _admin_orders_for_user(session, base_url, admin_header, user_id):
    r = call_api(session, base_url, "get", "/admin/orders", headers=admin_header)
    assert r.status_code == 200
    orders = r.json()
    assert isinstance(orders, list)
    return [o for o in orders if o.get("user_id") == user_id]


def _admin_order_by_id(session, base_url, admin_header, order_id):
    r = call_api(session, base_url, "get", "/admin/orders", headers=admin_header)
    assert r.status_code == 200
    for o in r.json():
        if o.get("order_id") == order_id:
            return o
    return None


def _admin_product_by_id(session, base_url, admin_header, product_id):
    r = call_api(session, base_url, "get", "/admin/products", headers=admin_header)
    assert r.status_code == 200
    for p in r.json():
        if p.get("product_id") == product_id:
            return p
    return None


def test_get_orders_matches_admin_orders_for_user(session, base_url, user_header, admin_header):
    r = call_api(session, base_url, "get", "/orders", headers=user_header)
    assert r.status_code == 200
    orders = r.json()
    assert isinstance(orders, list)

    admin_orders = _admin_orders_for_user(
        session, base_url, admin_header, _current_user_id(user_header)
    )
    admin_by_id = {o["order_id"]: o for o in admin_orders}

    assert len(orders) == len(admin_orders)
    for o in orders:
        assert "order_id" in o
        assert "total_amount" in o
        assert "payment_status" in o
        assert "order_status" in o
        assert o["order_id"] in admin_by_id
        assert o["total_amount"] == admin_by_id[o["order_id"]]["total_amount"]
        assert o["payment_status"] == admin_by_id[o["order_id"]]["payment_status"]
        assert o["order_status"] == admin_by_id[o["order_id"]]["order_status"]


def test_get_order_by_id_matches_admin(session, base_url, user_header, admin_header):
    orders = _admin_orders_for_user(session, base_url, admin_header, _current_user_id(user_header))
    if not orders:
        pytest.skip("No orders for current user")

    order_id = orders[0]["order_id"]
    r = call_api(session, base_url, "get", f"/orders/{order_id}", headers=user_header)
    assert r.status_code == 200
    data = r.json()

    assert data["order_id"] == order_id
    assert "items" in data
    assert "total_amount" in data
    assert "payment_status" in data
    assert "order_status" in data

    admin = _admin_order_by_id(session, base_url, admin_header, order_id)
    assert admin is not None
    assert data["total_amount"] == admin["total_amount"]
    assert data["payment_status"] == admin["payment_status"]
    assert data["order_status"] == admin["order_status"]


def test_get_order_by_id_nonexistent_returns_404(session, base_url, user_header):
    r = call_api(session, base_url, "get", "/orders/99999999", headers=user_header)
    assert r.status_code == 404


def test_get_invoice_fields_and_totals_are_consistent(session, base_url, user_header, admin_header):
    orders = _admin_orders_for_user(session, base_url, admin_header, _current_user_id(user_header))
    if not orders:
        pytest.skip("No orders for current user")

    order_id = orders[0]["order_id"]
    r = call_api(session, base_url, "get", f"/orders/{order_id}/invoice", headers=user_header)
    assert r.status_code == 200
    invoice = r.json()

    assert "order_id" in invoice
    assert "subtotal" in invoice
    assert "gst_amount" in invoice
    assert "total_amount" in invoice

    admin = _admin_order_by_id(session, base_url, admin_header, order_id)
    assert admin is not None
    assert invoice["total_amount"] == admin["total_amount"]
    assert invoice["gst_amount"] == admin["gst_amount"]
    assert invoice["subtotal"] + invoice["gst_amount"] == pytest.approx(invoice["total_amount"])


def test_cancel_nonexistent_order_returns_404(session, base_url, user_header):
    r = call_api(
        session,
        base_url,
        "post",
        "/orders/99999999/cancel",
        headers=user_header,
        json={},
    )
    assert r.status_code == 404


def test_cancel_delivered_order_returns_400(session, base_url, user_header, admin_header):
    delivered = next(
        (
            o
            for o in _admin_orders_for_user(
                session, base_url, admin_header, _current_user_id(user_header)
            )
            if o.get("order_status") == "DELIVERED"
        ),
        None,
    )
    if not delivered:
        pytest.skip("No delivered order for current user")

    r = call_api(
        session,
        base_url,
        "post",
        f"/orders/{delivered['order_id']}/cancel",
        headers=user_header,
        json={},
    )
    assert r.status_code == 400


def test_cancel_order_restores_stock_and_updates_admin_status(
    session, base_url, user_header, admin_header
):
    # Find a cancellable order (not DELIVERED/CANCELLED).
    candidate = next(
        (
            o
            for o in _admin_orders_for_user(
                session, base_url, admin_header, _current_user_id(user_header)
            )
            if o.get("order_status") not in {"DELIVERED", "CANCELLED"}
        ),
        None,
    )
    if not candidate:
        pytest.skip("No cancellable order for current user")

    order_id = candidate["order_id"]

    detail = call_api(session, base_url, "get", f"/orders/{order_id}", headers=user_header)
    assert detail.status_code == 200
    items = detail.json().get("items", [])
    if not items:
        pytest.skip("Order has no items to validate stock restore")

    stock_before = {}
    for it in items:
        prod = _admin_product_by_id(session, base_url, admin_header, it["product_id"])
        if prod is not None:
            stock_before[it["product_id"]] = prod["stock_quantity"]

    cancel = call_api(
        session,
        base_url,
        "post",
        f"/orders/{order_id}/cancel",
        headers=user_header,
        json={},
    )
    assert cancel.status_code == 200

    admin_order = _admin_order_by_id(session, base_url, admin_header, order_id)
    assert admin_order is not None
    assert admin_order["order_status"] == "CANCELLED"

    for it in items:
        pid = it["product_id"]
        if pid in stock_before:
            prod_after = _admin_product_by_id(session, base_url, admin_header, pid)
            assert prod_after is not None
            assert prod_after["stock_quantity"] >= stock_before[pid] + it["quantity"]
