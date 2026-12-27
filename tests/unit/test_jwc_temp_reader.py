from pathlib import Path

import pytest

from jw3d.io.jwc_temp_reader import parse_jwc_temp, read_jwc_temp
from jw3d.model.raw import RawArc, RawBlock, RawDrawing, RawLine, RawPoint, RawSolid, RawText

FIXTURE = Path(__file__).parents[1] / "fixtures" / "jw" / "rect-single" / "JWC_TEMP.TXT"
PEN = "lg0\nly1\nlc2\nlt1\n"


def parse(text: str) -> RawDrawing:
    return parse_jwc_temp(text.replace("\n", "\r\n").encode("cp932"))


def codes(drawing: RawDrawing) -> list[str]:
    return [d.code for d in drawing.diagnostics]


# --- 実機データ ---


def test_real_capture_is_read_without_any_loss() -> None:
    drawing = read_jwc_temp(FIXTURE)
    assert drawing.diagnostics == []
    lines = drawing.entities
    assert len(lines) == 4
    assert all(isinstance(e, RawLine) for e in lines)
    first = lines[0]
    assert isinstance(first, RawLine)
    assert (first.x1, first.y1, first.x2, first.y2) == (
        -67.5841645885287, 62.7699501246883, 67.5841645885287, 62.7699501246883,
    )  # fmt: skip
    pen = first.pen
    assert (pen.layer_group, pen.layer, pen.pen_color, pen.line_type) == (0, 0, 2, 1)


def test_real_capture_rectangle_is_closed() -> None:
    lines = [e for e in read_jwc_temp(FIXTURE).entities if isinstance(e, RawLine)]
    for current, following in zip(lines, lines[1:] + lines[:1], strict=True):
        assert (current.x2, current.y2) == (following.x1, following.y1)


def test_real_capture_header() -> None:
    header = read_jwc_temp(FIXTURE).header
    assert header.axis_angle == 0
    assert header.scales == (1.0,) * 16
    assert header.text_widths[1] == 2.5
    assert header.text_colors == (1, 1, 2, 2, 3, 3, 4, 4, 5, 5)
    assert header.selection_range[0] == -28.7001246882793


# --- ここから下は公開情報をもとにした合成データ ---


def test_attributes_carry_over_and_do_not_change_earlier_figures() -> None:
    drawing = parse(PEN + " 0 0 1 0\nlc6\nlyF\nlga\n 0 0 0 1\n")
    first, second = (e.pen for e in drawing.entities)
    assert (first.layer_group, first.layer, first.pen_color) == (0, 1, 2)
    assert (second.layer_group, second.layer, second.pen_color) == (10, 15, 6)


def test_layer_listing_does_not_change_current_layer() -> None:
    drawing = parse(PEN + "ly5 11\n 0 0 1 0\n")
    assert drawing.entities[0].pen.layer == 1
    assert codes(drawing) == ["V-P02"]


def test_rgb_color_is_cleared_by_next_color() -> None:
    drawing = parse(PEN + "lc10 8421376\n 0 0 1 0\nlc3\n 0 0 1 0\n")
    assert [(e.pen.pen_color, e.pen.rgb) for e in drawing.entities] == [(10, 8421376), (3, None)]


def test_circle_and_arc() -> None:
    drawing = parse(PEN + "ci 1 2 3\nci 1 2 3 0 90 1 0\nci 1 2 3 0 360 0.5 30\n")
    circle, arc, ellipse = drawing.entities
    assert isinstance(circle, RawArc) and circle.is_full
    assert isinstance(arc, RawArc) and not arc.is_full and arc.end_deg == 90
    assert isinstance(ellipse, RawArc) and ellipse.is_full and ellipse.flatness == 0.5
    assert codes(drawing) == ["V-P04"]


def test_text_keeps_spaces_quotes_and_style() -> None:
    drawing = parse(PEN + 'cn3\ncn"$<ＭＳ ゴシック>\nch 10 20 30 0 "@3D K=壁 H=3000 "A" \n')
    text = drawing.entities[0]
    assert isinstance(text, RawText)
    assert text.text == '@3D K=壁 H=3000 "A" '
    assert (text.x, text.y, text.dx, text.dy) == (10, 20, 30, 0)
    assert text.font == "ＭＳ ゴシック"
    assert text.style is not None and text.style.number == 3


def test_custom_text_size() -> None:
    drawing = parse(PEN + 'cn0 4 6 2 5\nch 0 0 1 0 "居間\n')
    text = drawing.entities[0]
    assert isinstance(text, RawText) and text.style is not None
    assert (text.style.width, text.style.height, text.style.color) == (4, 6, 5)


def test_curve_segments_share_an_id_until_terminator() -> None:
    drawing = parse(PEN + "pl\n 0 0 1 0\n 1 0 2 1\n#\n 5 5 6 6\n")
    assert [e.curve_id for e in drawing.entities if isinstance(e, RawLine)] == [1, 1, None]


def test_unterminated_curve_is_reported() -> None:
    assert "V-P05" in codes(parse(PEN + "pl\n 0 0 1 0\n"))


def test_dimension_line_is_marked() -> None:
    drawing = parse(PEN + 'msg\n 0 0 910 0\ncs 400 0 100 0 "910\n 0 0 0 1\n')
    lines = [e for e in drawing.entities if isinstance(e, RawLine)]
    assert [e.is_dimension for e in lines] == [True, False]


def test_point_solid_and_block() -> None:
    drawing = parse(PEN + 'pt 1 2\nsl 0 0 1 0 1 1\nBL 3 4 "便器\n#\n')
    point, solid, block = drawing.entities
    assert isinstance(point, RawPoint) and (point.x, point.y) == (1, 2)
    assert isinstance(solid, RawSolid) and len(solid.values) == 6
    assert isinstance(block, RawBlock) and block.name == "便器"


def test_picked_point() -> None:
    drawing = parse("hp1 12.5 -3\n")
    point = drawing.header.picked_points[0]
    assert (point.label, point.x, point.y) == ("1", 12.5, -3)


@pytest.mark.parametrize(
    ("record", "code"),
    [
        (" 0 0 1", "V-P03"),
        (" 0 0 nan 1", "V-P03"),
        (" 0 0 x 1", "V-P03"),
        ("ci 0 0 -1", "V-P03"),
        ("ch 0 0 1 0 text", "V-P03"),
        ("hs 1 1", "V-P03"),
        ("zz 1 2", "V-P02"),
    ],
)
def test_bad_line_is_reported_and_the_rest_survives(record: str, code: str) -> None:
    drawing = parse(PEN + record + "\n 0 0 1 0\n")
    assert len(drawing.entities) == 1
    problem = drawing.diagnostics[0]
    assert (problem.code, problem.line_no, problem.source_text) == (code, 5, record)
    assert problem.action


def test_figure_before_attributes_is_not_guessed() -> None:
    drawing = parse(" 0 0 1 0\n")
    assert drawing.entities == []
    assert codes(drawing) == ["V-P03"]


def test_undecodable_bytes_are_reported() -> None:
    drawing = parse_jwc_temp(PEN.encode() + b'ch 0 0 1 0 "A\xff\x81\n 0 0 1 0\n')
    assert len(drawing.entities) == 2
    assert codes(drawing) == ["V-P01", "V-P04"]
