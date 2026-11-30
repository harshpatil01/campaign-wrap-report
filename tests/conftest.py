"""Shared test fixtures: fresh synthetic data and one pipeline run."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from wrap import generate, pipeline


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("data")
    generate.write(out)
    return out


@pytest.fixture(scope="session")
def con(data_dir):
    return pipeline.run(input_dir=data_dir)


@pytest.fixture(scope="session")
def planted(data_dir) -> dict[str, set[str]]:
    key: dict[str, set[str]] = {}
    with (data_dir / "planted_issues.csv").open() as f:
        for row in csv.DictReader(f):
            key.setdefault(row["issue"], set()).add(row["line_id"])
    return key
