"""Tests of the real analyzer need the [ml] packages; without them they are not collected."""

from importlib.util import find_spec

import pytest

collect_ignore_glob = [] if find_spec("numpy") else ["test_*.py"]


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/real/" in item.nodeid:
            item.add_marker(pytest.mark.ml)
