"""JWC_TEMP.TXT パーサ（docs/02 3章）。

属性行が現在の状態を変え、図形行がその時点の状態を受け取る、という状態機械。
読めない行は、その行だけを捨てて診断に残す。
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

from jw3d.io.encoding import decode_cp932_lines
from jw3d.model.diagnostics import Diagnostic, Severity
from jw3d.model.raw import (
    PenState,
    PickedPoint,
    Raw2DEntity,
    RawArc,
    RawBlock,
    RawDrawing,
    RawLine,
    RawPoint,
    RawSolid,
    RawText,
    TextStyle,
)

LAYER_GROUP_COUNT = 16
TEXT_TYPE_COUNT = 10

# 実機データで書式を確かめていない図形。公開されている解説をもとに読んでいる。
_UNVERIFIED_FIGURES = {
    "ci", "pt", "pl", "BL", "msg",
    "sl", "sc", "se", "so", "sg",
    "ch", "cv", "cs", "cr", "co", "cp", "ct", "ck", "cz", "c2",
}  # fmt: skip

_HEADER_COUNTS = {
    "hk": 1,
    "hs": LAYER_GROUP_COUNT,
    "hcw": TEXT_TYPE_COUNT,
    "hch": TEXT_TYPE_COUNT,
    "hcd": TEXT_TYPE_COUNT,
    "hcc": TEXT_TYPE_COUNT,
    "hn": 4,
}
_SOLID_COUNTS = {"sl": (4, 6, 8), "sc": (8,), "se": (8,), "so": (8,), "sg": (8,)}

# レイヤ番号は16進1桁（0-9, A-F）。後ろに数値が続く行はレイヤの状態一覧で、別物。
_LAYER = re.compile(r"(lg|ly)([0-9A-Fa-f])\s*")
_PEN_COLOR = re.compile(r"lc(\d+)(?:\s+(\d+))?\s*")
_LINE_TYPE = re.compile(r"lt(\d+)\s*")
_TEXT_TYPE = re.compile(r"cn(\d+)(\s.*)?")
_FONT = re.compile(r'cn"\$<(.*)>.*')
_TEXT = re.compile(r'(c[hvsroptkz2])\s([^"]*)"(.*)')
_BLOCK = re.compile(r'BL\s([^"]*)"(.*)')
_PICKED = re.compile(r"hp(\S*)\s+(\S+)\s+(\S+).*")


class _BadRecord(Exception):
    """レコードの種類は分かるが、中身が書式に合わない。"""


def read_jwc_temp(path: Path) -> RawDrawing:
    return parse_jwc_temp(path.read_bytes())


def parse_jwc_temp(data: bytes) -> RawDrawing:
    return _Parser().run(data)


def _numbers(text: str, *counts: int) -> tuple[float, ...]:
    try:
        values = tuple(float(token) for token in text.split())
    except ValueError:
        raise _BadRecord("数値として読めない値がある") from None
    if not all(math.isfinite(v) for v in values):
        raise _BadRecord("数値が有限でない")
    if len(values) not in counts:
        expected = " か ".join(str(c) for c in counts)
        raise _BadRecord(f"数値が {expected} 個必要なのに {len(values)} 個ある")
    return values


class _Parser:
    def __init__(self) -> None:
        self.drawing = RawDrawing()
        self.layer_group: int | None = None
        self.layer: int | None = None
        self.pen_color: int | None = None
        self.rgb: int | None = None
        self.line_type: int | None = None
        self.text_style: TextStyle | None = None
        self.font: str | None = None
        self.curve_id: int | None = None
        self.curve_count = 0
        self.curve_line_no = 0
        self.expects_dimension_line = False
        self.unverified: Counter[str] = Counter()

    def run(self, data: bytes) -> RawDrawing:
        for line in decode_cp932_lines(data):
            if line.had_error:
                self._report(
                    "V-P01", "warning", "文字コードを変換できない文字がある",
                    "その文字を Shift_JIS で表せる文字に置き換えてください",
                    line.line_no, line.text,
                )  # fmt: skip
            try:
                known = self._record(line.line_no, line.text)
            except _BadRecord as reason:
                self._report(
                    "V-P03", "warning", f"行を読めないので捨てた: {reason}",
                    "この行の原文を添えて報告してください",
                    line.line_no, line.text,
                )  # fmt: skip
                continue
            if not known:
                self._report(
                    "V-P02", "warning", "知らない種類の行なので捨てた",
                    "この行の原文を添えて報告してください",
                    line.line_no, line.text,
                )  # fmt: skip
        if self.curve_id is not None:
            self._report(
                "V-P05", "warning", "曲線の終わり（#）が無いままファイルが終わった",
                "範囲選択をやり直してください",
                self.curve_line_no, "pl",
            )  # fmt: skip
        if self.unverified:
            found = ", ".join(f"{name}={n}" for name, n in sorted(self.unverified.items()))
            self._report(
                "V-P04", "info", f"実機で書式を確認していない図形を読んだ: {found}",
                "座標と大きさが図面と合っているか確認してください",
            )  # fmt: skip
        return self.drawing

    def _report(
        self,
        code: str,
        severity: Severity,
        message: str,
        action: str,
        line_no: int | None = None,
        source_text: str | None = None,
    ) -> None:
        self.drawing.diagnostics.append(
            Diagnostic(code, severity, message, action, line_no, source_text)
        )

    def _record(self, line_no: int, text: str) -> bool:
        """1行を処理する。知らない種類の行なら False を返す。"""
        if not text.strip():
            return True
        if text.startswith("#"):
            self.curve_id = None
            return True
        if text[0] in " +-.0123456789":
            self._line(line_no, text)
            return True
        return self._header(text) or self._state(text) or self._figure(line_no, text)

    def _header(self, text: str) -> bool:
        header = self.drawing.header
        name, _, rest = text.partition(" ")
        if name == "hq":
            return True
        if name == "file":
            header.drawing_file = rest.strip()
            return True
        if picked := _PICKED.fullmatch(text):
            x, y = _numbers(f"{picked[2]} {picked[3]}", 2)
            header.picked_points.append(PickedPoint(picked[1], x, y))
            return True
        if name not in _HEADER_COUNTS:
            return False
        values = _numbers(rest, _HEADER_COUNTS[name])
        match name:
            case "hk":
                header.axis_angle = values[0]
            case "hs":
                if min(values) <= 0:
                    raise _BadRecord("縮尺の分母が正の数でない")
                header.scales = values
            case "hcw":
                header.text_widths = values
            case "hch":
                header.text_heights = values
            case "hcd":
                header.text_spacings = values
            case "hcc":
                header.text_colors = values
            case "hn":
                header.selection_range = values
        return True

    def _state(self, text: str) -> bool:
        if m := _LAYER.fullmatch(text):
            if m[1] == "lg":
                self.layer_group = int(m[2], 16)
            else:
                self.layer = int(m[2], 16)
        elif m := _PEN_COLOR.fullmatch(text):
            self.pen_color = int(m[1])
            self.rgb = int(m[2]) if m[2] else None
        elif m := _LINE_TYPE.fullmatch(text):
            self.line_type = int(m[1])
        elif m := _FONT.fullmatch(text):
            self.font = m[1]
        elif m := _TEXT_TYPE.fullmatch(text):
            self.text_style = self._parse_text_style(int(m[1]), m[2] or "")
        else:
            return False
        return True

    @staticmethod
    def _parse_text_style(number: int, rest: str) -> TextStyle:
        if number != 0 or not rest.strip():
            return TextStyle(number)
        width, height, spacing, color = _numbers(rest, 4)
        return TextStyle(0, width, height, spacing, int(color))

    def _figure(self, line_no: int, text: str) -> bool:
        name = text.split(maxsplit=1)[0]
        if name not in _UNVERIFIED_FIGURES:
            return False
        rest = text[len(name) :]
        entity: Raw2DEntity
        if name == "pl":
            self.curve_count += 1
            self.curve_id = self.curve_count
            self.curve_line_no = line_no
            self.unverified[name] += 1
            return True
        if name == "msg":
            self.expects_dimension_line = True
            self.unverified[name] += 1
            return True
        pen = self._pen()
        if name == "ci":
            v = _numbers(rest, 3, 7)
            if v[2] <= 0:
                raise _BadRecord("半径が正の数でない")
            if len(v) == 3:
                entity = RawArc(pen, line_no, v[0], v[1], v[2])
            else:
                # 始点角と終点角が一周分ちがうときだけ、閉じた円とみなす。
                is_full = math.isclose(abs(v[4] - v[3]), 360.0, abs_tol=1e-9)
                entity = RawArc(
                    pen, line_no, v[0], v[1], v[2], v[3], v[4], v[5], v[6], is_full
                )
        elif name == "pt":
            v = _numbers(rest, 2, 5)
            entity = RawPoint(pen, line_no, v[0], v[1], v[2:])
        elif name in _SOLID_COUNTS:
            entity = RawSolid(pen, line_no, name, _numbers(rest, *_SOLID_COUNTS[name]))
        elif name == "BL":
            block = _BLOCK.fullmatch(text)
            if block is None:
                raise _BadRecord("ブロック名が無い")
            x, y = _numbers(block[1], 2)
            entity = RawBlock(pen, line_no, x, y, block[2])
        else:
            m = _TEXT.fullmatch(text)
            if m is None:
                raise _BadRecord('文字列の始まり（")が無い')
            x, y, dx, dy = _numbers(m[2], 4)
            entity = RawText(
                pen, line_no, name, x, y, dx, dy, m[3], self.text_style, self.font
            )
        self.drawing.entities.append(entity)
        self.unverified[name] += 1
        return True

    def _line(self, line_no: int, text: str) -> None:
        x1, y1, x2, y2 = _numbers(text, 4)
        self.drawing.entities.append(
            RawLine(
                self._pen(), line_no, x1, y1, x2, y2,
                curve_id=self.curve_id,
                is_dimension=self.expects_dimension_line,
            )
        )  # fmt: skip
        self.expects_dimension_line = False

    def _pen(self) -> PenState:
        if (
            self.layer_group is None
            or self.layer is None
            or self.pen_color is None
            or self.line_type is None
        ):
            raise _BadRecord("レイヤか線の指定より前に図形がある")
        return PenState(self.layer_group, self.layer, self.pen_color, self.line_type, self.rgb)
