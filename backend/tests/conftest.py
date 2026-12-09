import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

CENTER = (36.16, 36.20)  # (boylam, enlem)


@pytest.fixture(scope="session")
def demo_dem(tmp_path_factory) -> Path:
    from make_demo_dem import write_demo_dem

    return write_demo_dem(tmp_path_factory.mktemp("data") / "dem.tif", *CENTER)
