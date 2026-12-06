"""Shared test setup.

No test may call the real AI service: tests must be fast, free and give the
same result every time. This fixture runs before every test and makes any
real network call fail loudly.
"""

import pytest

import llm


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("A test tried to call the real AI service.")

    monkeypatch.setattr(llm.requests, "post", fail)
