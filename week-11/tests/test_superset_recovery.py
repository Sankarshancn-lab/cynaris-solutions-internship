from http.client import RemoteDisconnected
from io import BytesIO
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
from integrations.superset import dashboard as dash


def test_restart(monkeypatch):
    client = Mock()
    client.open.side_effect = [
        RemoteDisconnected(),
        BytesIO(b"OK"),
        ConnectionResetError(),
        BytesIO(b'{"access_token":"sample"}'),
        BytesIO(b'{"result":"csrf"}'),
        HTTPError("localhost", 503, "starting", {}, None),
        BytesIO(b'{"result":[1]}'),
    ]
    monkeypatch.setattr(dash, "build_opener", lambda *args: client)
    monkeypatch.setattr(dash.time, "sleep", lambda _: None)
    api = dash.API(8088, "test-only")
    assert api.call("chart/data", {})["result"] == [1]
    assert client.open.call_count == 7


@pytest.mark.parametrize(
    "method,path,error",
    [
        ("POST", "chart/", RemoteDisconnected()),
        ("PUT", "dashboard/1", ConnectionResetError()),
        ("POST", "security/login", HTTPError("localhost", 401, "invalid", {}, None)),
    ],
)
def test_no_unsafe_replay(method, path, error):
    api = dash.API.__new__(dash.API)
    api.client = Mock()
    api.client.open.side_effect = error
    api.headers = {}
    api.base = "http://127.0.0.1:8088"
    with pytest.raises(RuntimeError):
        api.call(path, {}, method)
    assert api.client.open.call_count == 1
