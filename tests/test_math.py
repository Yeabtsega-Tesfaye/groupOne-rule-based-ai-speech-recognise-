"""Tests for spoken and typed arithmetic in core.math_engine."""

import pytest

from core.math_engine import solve_math


@pytest.mark.parametrize(
    ("spoken", "exp_status", "exp_result"),
    [
        ("what is five plus three", "ok", "8"),
        ("5 + 3", "ok", "8"),
        ("twelve times twelve", "ok", "144"),
        ("one hundred and twenty divided by four", "ok", "30"),
        ("what is ten minus fifteen", "ok", "-5"),
        ("seven divided by two", "ok", "3.5"),
        ("two point five times four", "ok", "10"),
        ("to plus to", "ok", "4"),
        ("five times for", "ok", "20"),
        ("negative five plus three", "ok", "-2"),
        ("three thousand two hundred fifty plus 750", "ok", "4000"),
        ("twenty-five multiplied by four", "ok", "100"),
        ("(2 + 3) * 4", "ok", "20"),
        ("what is 0.1 + 0.2", "ok", "0.3"),
        ("5 x 3", "ok", "15"),
        ("1000000 * 1000000", "ok", "1000000000000"),
        ("what is 100 divided by 8 please", "ok", "12.5"),
        ("ten divided by zero", "zero", None),
        ("5 / 0", "zero", None),
        ("five plus", "invalid", None),
        ("2 ** 8", "invalid", None),
        ("open the pod bay doors", "none", None),
        ("i have two cats", "none", None),
        ("i want to know the time", "none", None),
        ("__import__('os').system('ls')", "none", None),
    ],
)
def test_math_engine(spoken, exp_status, exp_result):
    status, payload = solve_math(spoken)
    result = payload[1] if status == "ok" else None
    assert status == exp_status
    assert result == exp_result
