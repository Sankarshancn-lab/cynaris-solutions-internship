"""Synthetic inputs only; tests intentionally never touch the real holdout."""
import pandas as pd
import pytest
from metricloom_experiments.data import (
    FEATURES,
    features,
    partitions,
    synthetic_example,
)
from metricloom_experiments.training import models, scores


def fixture():
    rows = []
    for i, date in enumerate(("2015-01-01", "2016-09-01", "2017-09-01")):
        for j in range(30):
            rows.append({"order_id": f"order-{i}-{j}", "order_date": date,
                         "profit": -2 if j % 3 == 0 else 4, "sales": 10 + j,
                         "quantity": 1, "discount": 0.3 if j % 3 == 0 else 0,
                         "segment": "Consumer", "region": "West", "category": "Furniture",
                         "sub_category": "Chairs", "customer_id": "FAKE-ID",
                         "ship_mode": "Standard Class"})
    return pd.DataFrame(rows)


def test_feature_allowlist():
    x = features(fixture())
    assert list(x) == FEATURES
    assert not {"profit", "customer_id", "order_id", "ship_mode"} & set(x)


def test_train_validation_test_isolation():
    result = partitions(fixture())
    assert [len(p.y) for p in result.values()] == [30, 30, 30]
    assert [int(p.y.sum()) for p in result.values()] == [10, 10, 10]


def test_cross_partition_order_rejected():
    frame = fixture()
    frame.loc[30, "order_id"] = frame.loc[0, "order_id"]
    with pytest.raises(ValueError, match="Order leakage"):
        partitions(frame)


@pytest.mark.parametrize("name", list(models()))
def test_fit_score_and_inference(name):
    parts = partitions(fixture())
    model = models()[name].fit(parts["train"].x, parts["train"].y)
    metrics, _, _, _ = scores(model, parts["validation"])
    assert 0 <= metrics["average_precision"] <= 1
    assert len(model.predict(synthetic_example())) == 2
    assert ((model.predict_proba(synthetic_example()) >= 0) &
            (model.predict_proba(synthetic_example()) <= 1)).all()
