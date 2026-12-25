from unittest.mock import MagicMock, patch

import pytest
import requests
from metricloom_reporting.groq_service import _api, generate
from metricloom_reporting.insights import from_industries


def test_requests_transport_and_no_redirect():
    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 200
    response.iter_content.return_value = [b'{"data": []}']
    with patch("metricloom_reporting.groq_service.requests.request", return_value=response) as call:
        assert _api("/models", "test-key") == {"data": []}
    assert call.call_args.kwargs["allow_redirects"] is False
    assert call.call_args.kwargs["stream"] is True
    assert call.call_args.kwargs["headers"]["Authorization"] == "Bearer test-key"


def test_redirect_rejected():
    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 302
    with patch("metricloom_reporting.groq_service.requests.request", return_value=response):
        with pytest.raises(ValueError, match="Redirect"):
            _api("/models", "test-key")


def test_http_failure_is_safe_and_specific():
    response = requests.Response()
    response.status_code = 403
    def fail(*args):
        raise requests.exceptions.HTTPError("private provider detail", response=response)
    context = from_industries([("Example industry", 5)], sample_verified=True)
    report = generate(context, request_cloud=True, consent=True, api_key="test-key", transport=fail)
    assert report.source == "Deterministic fallback"
    assert "HTTP 403" in report.status
    assert "private provider detail" not in report.status
