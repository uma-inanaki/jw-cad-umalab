import re

from jw3d.model.geokey import geo_key
from jw3d.model.raw import PenState, RawArc, RawLine

PEN = PenState(0, 1, 2, 1)


def line(x1: float, y1: float, x2: float, y2: float, pen: PenState = PEN) -> RawLine:
    return RawLine(pen, 1, x1, y1, x2, y2)


def test_format_matches_the_schema() -> None:
    assert re.fullmatch(r"JW3D-[A-Z2-7]{10}", geo_key(line(0, 0, 1000, 0)))


def test_key_is_stable_across_releases() -> None:
    # 変わると、利用者の個別指示ファイルが全部外れる。
    assert geo_key(line(0, 0, 1000, 0)) == "JW3D-Q4KFF3ECYM"


def test_direction_and_tiny_noise_do_not_matter() -> None:
    key = geo_key(line(0, 0, 1000, 0))
    assert geo_key(line(1000, 0, 0, 0)) == key
    assert geo_key(line(-0.0001, 0.0001, 1000.0001, 0)) == key


def test_position_and_layer_matter_but_color_does_not() -> None:
    key = geo_key(line(0, 0, 1000, 0))
    assert geo_key(line(0, 1, 1000, 1)) != key
    assert geo_key(line(0, 0, 1000, 0, PenState(0, 2, 2, 1))) != key
    assert geo_key(line(0, 0, 1000, 0, PenState(0, 1, 6, 1))) == key


def test_arc_differs_from_full_circle() -> None:
    circle = RawArc(PEN, 1, 0, 0, 100)
    arc = RawArc(PEN, 1, 0, 0, 100, 0, 90, is_full=False)
    assert geo_key(circle) != geo_key(arc)
