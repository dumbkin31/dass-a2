import time

import pytest

from helpers import call_api


def _get_first_product_id(session, base_url, user_header):
    r = call_api(session, base_url, "get", "/products", headers=user_header)
    assert r.status_code == 200
    products = r.json()
    assert isinstance(products, list)
    if not products:
        return None
    return products[0]["product_id"]


def test_get_reviews_returns_expected_structure(session, base_url, user_header):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    r = call_api(session, base_url, "get", f"/products/{pid}/reviews", headers=user_header)
    assert r.status_code == 200
    data = r.json()

    assert "average_rating" in data
    assert "reviews" in data
    assert isinstance(data["average_rating"], (int, float))
    assert isinstance(data["reviews"], list)
    for review in data["reviews"]:
        assert "review_id" in review
        assert "user_id" in review
        assert "rating" in review
        assert "comment" in review


def test_post_review_success_and_get_reflects_it(session, base_url, user_header):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    comment = f"great product {int(time.time() * 1000)}"
    r = call_api(
        session,
        base_url,
        "post",
        f"/products/{pid}/reviews",
        headers=user_header,
        json={"rating": 5, "comment": comment},
    )
    assert r.status_code == 200
    body = r.json()
    assert "review_id" in body

    g = call_api(session, base_url, "get", f"/products/{pid}/reviews", headers=user_header)
    assert g.status_code == 200
    reviews = g.json()["reviews"]
    assert any(rv.get("review_id") == body["review_id"] for rv in reviews)


@pytest.mark.parametrize("rating", [0, 6])
def test_post_review_invalid_rating_returns_400(session, base_url, user_header, rating):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    r = call_api(
        session,
        base_url,
        "post",
        f"/products/{pid}/reviews",
        headers=user_header,
        json={"rating": rating, "comment": "ok"},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("comment", ["", "X" * 201])
def test_post_review_invalid_comment_length_returns_400(
    session, base_url, user_header, comment
):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    r = call_api(
        session,
        base_url,
        "post",
        f"/products/{pid}/reviews",
        headers=user_header,
        json={"rating": 4, "comment": comment},
    )
    assert r.status_code == 400


@pytest.mark.parametrize("payload", [{"comment": "ok"}, {"rating": 5}, {}])
def test_post_review_missing_fields_returns_400(session, base_url, user_header, payload):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    r = call_api(
        session,
        base_url,
        "post",
        f"/products/{pid}/reviews",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"rating": "5", "comment": "ok"},
        {"rating": 5, "comment": ["ok"]},
        {"rating": None, "comment": "ok"},
        {"rating": {"v": 5}, "comment": "ok"},
    ],
)
def test_post_review_wrong_data_types_return_400(session, base_url, user_header, payload):
    pid = _get_first_product_id(session, base_url, user_header)
    if pid is None:
        pytest.skip("No products available")

    r = call_api(
        session,
        base_url,
        "post",
        f"/products/{pid}/reviews",
        headers=user_header,
        json=payload,
    )
    assert r.status_code == 400
