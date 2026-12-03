import importlib

import pytest


@pytest.mark.parametrize("name", ["echo_core", "echo_api", "echo_ingest", "echo_ui"])
def test_package_imports(name: str) -> None:
    assert importlib.import_module(name)
