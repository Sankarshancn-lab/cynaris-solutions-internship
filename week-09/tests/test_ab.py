"""Numerical checks for the simulated checkout comparison."""
import math

import pytest
from metricloom_experiments.ab_testing import compare, simulate
from scipy.stats import chi2_contingency


def test_equal_rates():
    assert compare(40, 100, 80, 200)["p_value"] == 1


def test_known_difference():
    result = compare(100, 1000, 150, 1000)
    assert math.isclose(result["effect_pp"], 5)
    assert 0 < result["ci_low_pp"] < 5 < result["ci_high_pp"]


def test_independent_chi_square_check():
    expected = chi2_contingency([[60, 440], [100, 500]], correction=False)[1]
    assert math.isclose(compare(60, 500, 100, 600)["p_value"], expected)


def test_reversing_groups():
    a, b = compare(30, 100, 50, 100), compare(50, 100, 30, 100)
    assert a["p_value"] == b["p_value"]
    assert a["ci_low_pp"] == -b["ci_high_pp"]


def test_small_cells():
    with pytest.raises(ValueError):
        compare(2, 100, 70, 100)


def test_reproducible():
    assert simulate() == simulate()
