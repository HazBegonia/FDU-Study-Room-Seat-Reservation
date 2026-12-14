from tests.conftest import login


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _spaces(client, token: str):
    response = client.get("/api/v1/spaces", headers=_auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def test_list_spaces_returns_seed_data(client):
    token = login(client, "student1")

    body = _spaces(client, token)

    assert body["total"] == 2
    assert {item["code"] for item in body["items"]} == {"LIB-3F-01", "CS-101"}


def test_filter_spaces_by_category(client):
    token = login(client, "student1")

    response = client.get(
        "/api/v1/spaces",
        params={"category": "department"},
        headers=_auth(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["code"] == "CS-101"


def test_get_seat_by_id(client):
    token = login(client, "student1")

    response = client.get("/api/v1/seats/1", headers=_auth(token))

    assert response.status_code == 200
    assert response.json()["code"] == "A-01"
    assert response.json()["space_id"] == 1


def test_list_seats_and_filter_by_socket(client):
    token = login(client, "student1")
    spaces = _spaces(client, token)["items"]
    lib = next(item for item in spaces if item["code"] == "LIB-3F-01")

    all_seats = client.get(
        f"/api/v1/spaces/{lib['id']}/seats",
        headers=_auth(token),
    )
    assert all_seats.status_code == 200
    assert all_seats.json()["total"] == 5

    rail_seats = client.get(
        f"/api/v1/spaces/{lib['id']}/seats",
        params={"socket_type": "rail"},
        headers=_auth(token),
    )
    assert rail_seats.status_code == 200
    assert rail_seats.json()["total"] == 2
    assert {item["code"] for item in rail_seats.json()["items"]} == {"A-02", "A-03"}

    ordinary_seats = client.get(
        f"/api/v1/spaces/{lib['id']}/seats",
        params={"socket_type": "ordinary"},
        headers=_auth(token),
    )
    assert ordinary_seats.status_code == 200
    assert [item["code"] for item in ordinary_seats.json()["items"]] == ["A-05"]


def test_student_cannot_create_space(client):
    token = login(client, "student1")

    response = client.post(
        "/api/v1/spaces",
        headers=_auth(token),
        json={"code": "STU-01", "name": "学生空间", "category": "public"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_room_admin_can_create_space_and_duplicate_is_rejected(client):
    token = login(client, "roomadmin1")
    payload = {"code": "TEST-01", "name": "测试空间", "category": "public"}

    created = client.post("/api/v1/spaces", headers=_auth(token), json=payload)
    assert created.status_code == 201
    assert created.json()["version"] == 1

    duplicate = client.post("/api/v1/spaces", headers=_auth(token), json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "SPACE_CODE_EXISTS"


def test_room_admin_can_manage_seats_in_any_space(client):
    token = login(client, "roomadmin1")
    spaces = _spaces(client, token)["items"]
    cs = next(item for item in spaces if item["code"] == "CS-101")

    created = client.post(
        f"/api/v1/spaces/{cs['id']}/seats",
        headers=_auth(token),
        json={"code": "B-99", "socket_types": ["fixed"]},
    )

    assert created.status_code == 201
    assert created.json()["space_id"] == cs["id"]


def test_space_update_detects_version_conflict(client):
    token = login(client, "roomadmin1")
    spaces = _spaces(client, token)["items"]
    lib = next(item for item in spaces if item["code"] == "LIB-3F-01")

    updated = client.patch(
        f"/api/v1/spaces/{lib['id']}",
        headers=_auth(token),
        json={"name": "图书馆三楼自习室 A", "version": lib["version"]},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == lib["version"] + 1

    stale = client.patch(
        f"/api/v1/spaces/{lib['id']}",
        headers=_auth(token),
        json={"name": "过期更新", "version": lib["version"]},
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "VERSION_CONFLICT"


def test_duplicate_seat_code_is_rejected(client):
    token = login(client, "roomadmin1")
    spaces = _spaces(client, token)["items"]
    lib = next(item for item in spaces if item["code"] == "LIB-3F-01")

    response = client.post(
        f"/api/v1/spaces/{lib['id']}/seats",
        headers=_auth(token),
        json={"code": "A-01", "socket_types": ["fixed"]},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "SEAT_CODE_EXISTS"


def test_create_seat_with_invalid_socket_type(client):
    token = login(client, "roomadmin1")
    spaces = _spaces(client, token)["items"]
    lib = next(item for item in spaces if item["code"] == "LIB-3F-01")

    response = client.post(
        f"/api/v1/spaces/{lib['id']}/seats",
        headers=_auth(token),
        json={"code": "A-99", "socket_types": ["wireless"]},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_SOCKET_TYPE"


def test_open_rules_are_seeded_and_validated(client):
    token = login(client, "roomadmin1")
    spaces = _spaces(client, token)["items"]
    lib = next(item for item in spaces if item["code"] == "LIB-3F-01")

    rules = client.get(
        f"/api/v1/spaces/{lib['id']}/open-rules",
        headers=_auth(token),
    )
    assert rules.status_code == 200
    assert len(rules.json()["rules"]) == 7

    invalid = client.put(
        f"/api/v1/spaces/{lib['id']}/open-rules",
        headers=_auth(token),
        json={
            "timezone": "Asia/Shanghai",
            "rules": [{"weekday": 1, "open_time": "22:00", "close_time": "08:00"}],
            "exceptions": [],
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "INVALID_OPEN_RULE"


def test_create_space_adds_default_open_rules(client):
    token = login(client, "roomadmin1")
    created = client.post(
        "/api/v1/spaces",
        headers=_auth(token),
        json={"code": "TEST-RULES", "name": "默认规则测试", "category": "public"},
    )
    assert created.status_code == 201, created.text
    space_id = created.json()["id"]

    rules = client.get(f"/api/v1/spaces/{space_id}/open-rules", headers=_auth(token))
    assert rules.status_code == 200
    assert rules.json()["rules"] == [
        {"weekday": 1, "open_time": "08:00", "close_time": "22:00", "valid_from": None, "valid_to": None},
        {"weekday": 2, "open_time": "08:00", "close_time": "22:00", "valid_from": None, "valid_to": None},
        {"weekday": 3, "open_time": "08:00", "close_time": "22:00", "valid_from": None, "valid_to": None},
        {"weekday": 4, "open_time": "08:00", "close_time": "22:00", "valid_from": None, "valid_to": None},
        {"weekday": 5, "open_time": "08:00", "close_time": "22:00", "valid_from": None, "valid_to": None},
        {"weekday": 6, "open_time": "09:00", "close_time": "21:00", "valid_from": None, "valid_to": None},
        {"weekday": 7, "open_time": "09:00", "close_time": "21:00", "valid_from": None, "valid_to": None},
    ]
