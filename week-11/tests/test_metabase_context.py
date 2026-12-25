from unittest.mock import Mock

import pytest
from integrations.metabase.service import execute_saved


def placement():
    return {
        40: dict(
            id=96,
            parameter_mappings=[
                dict(
                    parameter_id="region",
                    card_id=40,
                    target=["dimension", ["field", 8, None]],
                )
            ],
        )
    }


def client():
    api = Mock()
    api.call.return_value = {"status": "completed", "data": {"rows": [[108418.45]]}}
    return api


def test_dashboard_parameter():
    api = client()
    result = execute_saved(
        api,
        "dashboard/7",
        placement(),
        40,
        ({"id": "region", "type": "string/="}, "West"),
    )
    assert result == [[108418.45]]
    api.call.assert_called_once_with(
        "dashboard/7/dashcard/96/card/40/query",
        dict(
            parameters=[
                dict(
                    id="region",
                    type="string/=",
                    target=["dimension", ["field", 8, None]],
                    value=["West"],
                )
            ]
        ),
    )


def test_unfiltered_dashboard():
    api = client()
    execute_saved(api, "dashboard/7", placement(), 40)
    api.call.assert_called_once_with(
        "dashboard/7/dashcard/96/card/40/query", {"parameters": []}
    )


def test_standalone_sql():
    api = client()
    execute_saved(api, "dashboard/7", placement(), 48)
    api.call.assert_called_once_with("card/48/query", {"parameters": []})


def test_missing_mapping():
    api = client()
    with pytest.raises(RuntimeError):
        execute_saved(
            api,
            "dashboard/7",
            placement(),
            40,
            ({"id": "category", "type": "string/="}, "Technology"),
        )
    api.call.assert_not_called()
