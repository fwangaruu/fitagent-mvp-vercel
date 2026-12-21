import pytest
from app.integrations.hevy_client import HevyClient


class FakeResponse:
    def __init__(self, data):
        self.data = data
    def raise_for_status(self):
        return None
    def json(self):
        return self.data


class FakeSession:
    def __init__(self, pages):
        self.pages = pages
        self.headers = {}
        self.calls = []
    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        page = (params or {}).get("page", 1)
        return FakeResponse(self.pages[page])
    def close(self):
        pass


def test_pagination_and_duplicate_removal():
    session = FakeSession({
        1: {"page_count": 2, "workouts": [{"id": "a"}]},
        2: {"page_count": 2, "workouts": [{"id": "a"}, {"id": "b"}]}
    })
    client = HevyClient(api_key="test", session=session)
    result = client.get_all_workouts()
    assert [w["id"] for w in result] == ["a", "b"]
    assert len(session.calls) == 2


def test_invalid_page_size():
    client = HevyClient(api_key="test", session=FakeSession({}))
    with pytest.raises(ValueError):
        client.get_workouts(page_size=11)


def test_unexpected_response_fails():
    session = FakeSession({1: {"not_workouts": []}})
    client = HevyClient(api_key="test", session=session)
    with pytest.raises(RuntimeError):
        client.get_workouts()
