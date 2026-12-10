import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from make_demo_region import CENTER, write_demo_region  # noqa: E402


@pytest.fixture(scope="session")
def region_dir(tmp_path_factory) -> Path:
    return write_demo_region(tmp_path_factory.mktemp("data") / "demo")


@pytest.fixture(scope="session")
def region(region_dir):
    from app.region import load_region

    return load_region(region_dir)


@pytest.fixture(scope="session")
def graphs(region):
    from app.graph import GraphCache

    return GraphCache(region)


@pytest.fixture
def center():
    return CENTER
