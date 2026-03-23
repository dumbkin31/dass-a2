import pytest

from helpers import call_api


def _extract_created_address(response_json):
	# API may return created object at top level or nested under "address".
	if isinstance(response_json, dict) and isinstance(response_json.get("address"), dict):
		return response_json["address"]
	return response_json


def _valid_address_payload(**overrides):
	payload = {
		"label": "HOME",
		"street": "12345 MG Road",
		"city": "Pune",
		"pincode": "1234567",
		"is_default": False,
	}
	payload.update(overrides)
	return payload


def _create_address(session, base_url, user_header, **overrides):
	payload = _valid_address_payload(**overrides)
	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code in {200, 201}
	return _extract_created_address(r.json())


def _current_user_id(user_header):
	return int(user_header["X-User-ID"])


def _get_admin_addresses(session, base_url, admin_header):
	r = call_api(session, base_url, "get", "/admin/addresses", headers=admin_header)
	assert r.status_code == 200
	data = r.json()
	assert isinstance(data, list)
	return data


def _get_admin_addresses_for_user(session, base_url, admin_header, user_id):
	addresses = _get_admin_addresses(session, base_url, admin_header)
	return [a for a in addresses if a.get("user_id") == user_id]


def _get_admin_address_by_id(session, base_url, admin_header, address_id):
	for address in _get_admin_addresses(session, base_url, admin_header):
		if address.get("address_id") == address_id:
			return address
	return None


@pytest.fixture
def cleanup_new_addresses(session, base_url, user_header, admin_header):
	user_id = _current_user_id(user_header)
	before_ids = {
		a["address_id"]
		for a in _get_admin_addresses_for_user(session, base_url, admin_header, user_id)
		if "address_id" in a
	}

	yield

	for address in _get_admin_addresses_for_user(session, base_url, admin_header, user_id):
		address_id = address.get("address_id")
		if address_id not in before_ids:
			call_api(session, base_url, "delete", f"/addresses/{address_id}", headers=user_header)


def test_get_addresses_success_returns_list_of_address_objects(
	session, base_url, user_header, admin_header
):
	r = call_api(session, base_url, "get", "/addresses", headers=user_header)
	assert r.status_code == 200

	data = r.json()
	assert isinstance(data, list)

	user_id = _current_user_id(user_header)
	admin_addresses = _get_admin_addresses_for_user(session, base_url, admin_header, user_id)
	admin_by_id = {a["address_id"]: a for a in admin_addresses}

	assert len(data) == len(admin_addresses)

	default_count = 0
	for address in data:
		assert isinstance(address, dict)
		assert "address_id" in address
		assert "label" in address
		assert "street" in address
		assert "city" in address
		assert "pincode" in address
		assert "is_default" in address

		assert isinstance(address["address_id"], int)
		assert address["label"] in {"HOME", "OFFICE", "OTHER"}
		assert isinstance(address["street"], str)
		assert isinstance(address["city"], str)
		assert isinstance(address["pincode"], str)
		assert address["pincode"].isdigit() and len(address["pincode"]) == 6
		assert isinstance(address["is_default"], bool)

		assert address["address_id"] in admin_by_id
		admin_address = admin_by_id[address["address_id"]]
		assert admin_address["user_id"] == user_id
		assert address["label"] == admin_address["label"]
		assert address["street"] == admin_address["street"]
		assert address["city"] == admin_address["city"]
		assert address["pincode"] == admin_address["pincode"]
		assert address["is_default"] == admin_address["is_default"]

		if address["is_default"]:
			default_count += 1

	# At most one default address should exist for a user.
	assert default_count <= 1


def test_post_address_success_returns_message_and_created_object(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	payload = _valid_address_payload(label="OFFICE", is_default=False, pincode="7654321")

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code in {200, 201}

	data = r.json()
	assert isinstance(data, dict)
	assert "message" in data

	created = _extract_created_address(data)
	assert isinstance(created, dict)
	assert "address_id" in created
	assert isinstance(created["address_id"], int)
	assert created["label"] == payload["label"]
	assert created["street"] == payload["street"]
	assert created["city"] == payload["city"]
	assert created["pincode"] == payload["pincode"]
	assert created["is_default"] == payload["is_default"]

	admin_address = _get_admin_address_by_id(
		session, base_url, admin_header, created["address_id"]
	)
	assert admin_address is not None
	assert admin_address["user_id"] == _current_user_id(user_header)
	assert admin_address["label"] == payload["label"]
	assert admin_address["street"] == payload["street"]
	assert admin_address["city"] == payload["city"]
	assert admin_address["pincode"] == payload["pincode"]
	assert admin_address["is_default"] == payload["is_default"]


@pytest.mark.parametrize(
	"field,bad_value",
	[
		("label", "home"),
		("label", ""),
		("street", "1234"),
		("street", "X" * 101),
		("city", "A"),
		("city", "Y" * 51),
		("pincode", "12345"),
		("pincode", "1234567"),
		("pincode", "12ab56"),
	],
)
def test_post_address_invalid_input_returns_400(
	session, base_url, user_header, cleanup_new_addresses, field, bad_value
):
	payload = _valid_address_payload()
	payload[field] = bad_value

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code == 400


@pytest.mark.parametrize("missing_field", ["label", "street", "city", "pincode"])
def test_post_address_missing_required_field_returns_400(
	session, base_url, user_header, cleanup_new_addresses, missing_field
):
	payload = _valid_address_payload()
	payload.pop(missing_field)

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"field,bad_value",
	[
		("label", 10),
		("label", ["HOME"]),
		("street", 99999),
		("street", ["12345 MG Road"]),
		("city", 42),
		("city", {"name": "Pune"}),
		("pincode", 7654321),
		("pincode", ["7654321"]),
		("is_default", "false"),
		("is_default", 1),
	],
)
def test_post_address_wrong_data_type_returns_400(
	session, base_url, user_header, cleanup_new_addresses, field, bad_value
):
	payload = _valid_address_payload()
	payload[field] = bad_value

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code == 400


@pytest.mark.parametrize(
	"payload_override",
	[
		{"street": "12345", "city": "AB"},
		{"street": "S" * 100, "city": "C" * 50},
	],
)
def test_post_address_boundary_valid_inputs_succeed(
	session, base_url, user_header, cleanup_new_addresses, payload_override
):
	payload = _valid_address_payload(**payload_override)

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code in {200, 201}


def test_post_address_new_default_unsets_previous_defaults(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	payload = _valid_address_payload(label="OTHER", is_default=True)

	r = call_api(session, base_url, "post", "/addresses", headers=user_header, json=payload)
	assert r.status_code in {200, 201}

	created = _extract_created_address(r.json())
	created_id = created["address_id"]

	addresses = _get_admin_addresses_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)

	defaults = [a for a in addresses if a.get("is_default")]
	assert len(defaults) == 1
	assert defaults[0]["address_id"] == created_id


def test_put_address_updates_street_and_response_shows_new_data(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	created = _create_address(
		session,
		base_url,
		user_header,
		label="OFFICE",
		street="12345 First Street",
		city="Pune",
		pincode="7654321",
		is_default=False,
	)
	address_id = created["address_id"]

	new_street = "54321 Updated Avenue"
	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{address_id}",
		headers=user_header,
		json={"street": new_street, "is_default": False},
	)
	assert r.status_code == 200

	updated = _extract_created_address(r.json()) if isinstance(r.json(), dict) else r.json()
	if isinstance(updated, dict) and "street" in updated:
		assert updated["street"] == new_street

	stored = _get_admin_address_by_id(session, base_url, admin_header, address_id)
	assert stored is not None
	assert stored["user_id"] == _current_user_id(user_header)
	assert stored["street"] == new_street


def test_put_address_cannot_change_label_city_pincode(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	created = _create_address(
		session,
		base_url,
		user_header,
		label="HOME",
		street="99999 Original Road",
		city="Delhi",
		pincode="7654321",
		is_default=False,
	)
	address_id = created["address_id"]

	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{address_id}",
		headers=user_header,
		json={
			"street": "11111 Changed Street",
			"is_default": False,
			"label": "OTHER",
			"city": "Mumbai",
			"pincode": "1234567",
		},
	)
	assert r.status_code == 200

	stored = _get_admin_address_by_id(session, base_url, admin_header, address_id)
	assert stored is not None
	assert stored["user_id"] == _current_user_id(user_header)
	assert stored["street"] == "11111 Changed Street"
	assert stored["label"] == "HOME"
	assert stored["city"] == "Delhi"
	assert stored["pincode"] == "7654321"


@pytest.mark.parametrize("street", ["1234", "X" * 101])
def test_put_address_invalid_street_length_returns_400(
	session, base_url, user_header, cleanup_new_addresses, street
):
	created = _create_address(
		session,
		base_url,
		user_header,
		street="22222 Stable Street",
		pincode="7654321",
	)

	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{created['address_id']}",
		headers=user_header,
		json={"street": street, "is_default": False},
	)
	assert r.status_code == 400


@pytest.mark.parametrize("street", ["12345", "Y" * 100])
def test_put_address_street_boundary_lengths_are_valid(
	session, base_url, user_header, admin_header, cleanup_new_addresses, street
):
	created = _create_address(
		session,
		base_url,
		user_header,
		street="77777 Base Street",
		pincode="7654321",
	)

	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{created['address_id']}",
		headers=user_header,
		json={"street": street, "is_default": False},
	)
	assert r.status_code == 200

	stored = _get_admin_address_by_id(
		session, base_url, admin_header, created["address_id"]
	)
	assert stored is not None
	assert stored["user_id"] == _current_user_id(user_header)
	assert stored["street"] == street


def test_put_address_set_default_unsets_other_defaults(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	first = _create_address(
		session,
		base_url,
		user_header,
		street="88888 First Default",
		pincode="7654321",
		is_default=True,
	)
	second = _create_address(
		session,
		base_url,
		user_header,
		street="99999 Second Candidate",
		pincode="8765432",
		is_default=False,
	)

	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{second['address_id']}",
		headers=user_header,
		json={"street": "99999 Second Candidate", "is_default": True},
	)
	assert r.status_code == 200

	addresses = _get_admin_addresses_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)

	defaults = [a for a in addresses if a.get("is_default")]
	assert len(defaults) == 1
	assert defaults[0]["address_id"] == second["address_id"]

	first_row = _get_admin_address_by_id(session, base_url, admin_header, first["address_id"])
	assert first_row is not None
	assert first_row["user_id"] == _current_user_id(user_header)
	assert first_row["is_default"] is False


def test_put_address_nonexistent_address_id_returns_404(session, base_url, user_header):
	r = call_api(
		session,
		base_url,
		"put",
		"/addresses/99999999",
		headers=user_header,
		json={"street": "12345 Any Street", "is_default": False},
	)
	assert r.status_code == 404


@pytest.mark.parametrize(
	"payload",
	[
		{"street": 12345, "is_default": False},
		{"street": ["12345 Road"], "is_default": False},
		{"street": "12345 Road", "is_default": "true"},
		{"street": "12345 Road", "is_default": 1},
	],
)
def test_put_address_wrong_data_type_returns_400(
	session, base_url, user_header, cleanup_new_addresses, payload
):
	created = _create_address(
		session,
		base_url,
		user_header,
		street="12345 Stable Street",
		pincode="7654321",
	)

	r = call_api(
		session,
		base_url,
		"put",
		f"/addresses/{created['address_id']}",
		headers=user_header,
		json=payload,
	)
	assert r.status_code == 400


def test_delete_address_nonexistent_id_returns_404(session, base_url, user_header):
	r = call_api(
		session,
		base_url,
		"delete",
		"/addresses/99999999",
		headers=user_header,
	)
	assert r.status_code == 404


def test_delete_address_removes_it_from_get_results(
	session, base_url, user_header, admin_header, cleanup_new_addresses
):
	created = _create_address(
		session,
		base_url,
		user_header,
		label="OTHER",
		street="12345 Delete Me Road",
		city="Pune",
		pincode="7654321",
		is_default=False,
	)
	address_id = created["address_id"]

	delete_resp = call_api(
		session,
		base_url,
		"delete",
		f"/addresses/{address_id}",
		headers=user_header,
	)
	assert delete_resp.status_code in {200, 204}

	addresses = _get_admin_addresses_for_user(
		session, base_url, admin_header, _current_user_id(user_header)
	)
	assert all(a.get("address_id") != address_id for a in addresses)


def test_delete_address_already_deleted_returns_404(
	session, base_url, user_header, cleanup_new_addresses
):
	created = _create_address(
		session,
		base_url,
		user_header,
		street="54321 One Time Delete",
		pincode="8765432",
	)
	address_id = created["address_id"]

	first_delete = call_api(
		session,
		base_url,
		"delete",
		f"/addresses/{address_id}",
		headers=user_header,
	)
	assert first_delete.status_code in {200, 204}

	second_delete = call_api(
		session,
		base_url,
		"delete",
		f"/addresses/{address_id}",
		headers=user_header,
	)
	assert second_delete.status_code == 404
