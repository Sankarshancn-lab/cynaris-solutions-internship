"""Unit tests for Week 5 Day 1 validation."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from pandasai_analysis import (  # noqa: E402
    QueryCase,
    approve_question,
    check_generated_code,
    compare_answers,
)


def test_numeric_comparison():
    assert compare_answers(100.25, 100.25)


def test_numeric_rounding():
    assert compare_answers(100.254, 100.25)


def test_incorrect_numeric_answer():
    assert not compare_answers(100, 101, 0)


def test_string_comparison():
    assert compare_answers("West", "west")


def test_incorrect_category():
    assert not compare_answers("West", "East")


def test_invalid_numeric_answer():
    assert not compare_answers(100, "unknown")


def test_boolean_answer_rejected():
    assert not compare_answers(1, True)


def test_approved_question():
    cases = [QueryCase("Q01", "Total sales?", 100)]
    approve_question("Total sales?", cases)


def test_unknown_question_rejected():
    cases = [QueryCase("Q01", "Total sales?", 100)]

    with pytest.raises(ValueError):
        approve_question("Unknown question", cases)


def test_valid_generated_code():
    code = (
        'df = execute_sql_query("SELECT SUM(sales) FROM t")\n'
        'result = {"type": "number", "value": df.iloc[0, 0]}'
    )

    check_generated_code(code)


def test_disallowed_import_rejected():
    with pytest.raises(ValueError):
        check_generated_code("import os")


def test_multiple_sql_calls_rejected():
    code = 'a = execute_sql_query("SELECT 1")\nb = execute_sql_query("SELECT 2")'

    with pytest.raises(ValueError):
        check_generated_code(code)
