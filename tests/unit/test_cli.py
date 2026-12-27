import json
from pathlib import Path

import pytest

from jw3d.cli import main

FIXTURE = Path(__file__).parents[1] / "fixtures" / "jw" / "rect-single" / "JWC_TEMP.TXT"


def test_dump_leaves_input_untouched(capfdbinary: pytest.CaptureFixture[bytes]) -> None:
    before = FIXTURE.read_bytes()
    assert main(["dump", "--temp", str(FIXTURE)]) == 0
    result = json.loads(capfdbinary.readouterr().out)
    assert [e["type"] for e in result["entities"]] == ["RawLine"] * 4
    assert FIXTURE.read_bytes() == before


def test_missing_file_is_an_error(tmp_path: Path) -> None:
    assert main(["dump", "--temp", str(tmp_path / "none.txt")]) == 1
