"""Tests for calculator module."""

from calculator import add, subtract, multiply, divide, average


def test_add():
    assert add(2, 3) == 5
    assert add(-1, 1) == 0


def test_subtract():
    assert subtract(5, 3) == 2
    assert subtract(0, 5) == -5


def test_multiply():
    assert multiply(3, 4) == 12
    assert multiply(-2, 3) == -6


def test_divide():
    assert divide(10, 2) == 5.0
    assert divide(7, 2) == 3.5


def test_average():
    assert average([1, 2, 3]) == 2.0
    assert average([10, 20, 30]) == 20.0
    assert average([1, 2]) == 1.5  # This will fail due to the bug
