from unittest.mock import MagicMock

import requests
from metricloom_reporting.platform_ui import HEALTH_URL, api_readiness


def test_api_readiness():
    session = MagicMock()
    session.__enter__.return_value = session
    session.get.return_value.status_code = 200
    session.get.return_value.json.return_value = {"status": "ok"}
    assert api_readiness(lambda: session) == "Ready"
    assert session.get.call_args.args[0] == HEALTH_URL
    assert session.get.call_args.kwargs["allow_redirects"] is False
    assert session.trust_env is False


def test_api_offline_and_degraded():
    session = MagicMock()
    session.__enter__.return_value = session
    session.get.return_value.status_code = 503
    assert api_readiness(lambda: session) == "Degraded"
    session.get.side_effect = requests.exceptions.ConnectionError("private detail")
    assert api_readiness(lambda: session) == "Offline"
