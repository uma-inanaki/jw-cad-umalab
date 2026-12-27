"""Jw_cad から受け取った2次元図形。属性解決も座標補正もしていない生の値を持つ。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypeAlias

from jw3d.model.diagnostics import Diagnostic


@dataclass(frozen=True, slots=True)
class PenState:
    """図形を読んだ時点のレイヤと線の状態。"""

    layer_group: int
    """0..15（Jw_cad の表示では 0-9, A-F）"""
    layer: int
    """0..15"""
    pen_color: int
    line_type: int
    rgb: int | None = None
    """任意色（lc10）のときの色値。"""


@dataclass(frozen=True, slots=True)
class TextStyle:
    """文字種。number が 0 のときだけ、大きさを個別に持つ。"""

    number: int
    width: float | None = None
    height: float | None = None
    spacing: float | None = None
    color: int | None = None


@dataclass(frozen=True, slots=True)
class RawLine:
    pen: PenState
    line_no: int
    x1: float
    y1: float
    x2: float
    y2: float
    curve_id: int | None = None
    """曲線（pl）の一部なら、曲線ごとの番号。"""
    is_dimension: bool = False
    """寸法図形（msg）の寸法線。壁の候補にしてはいけない。"""


@dataclass(frozen=True, slots=True)
class RawArc:
    """円・円弧・楕円。角度の単位は度。"""

    pen: PenState
    line_no: int
    cx: float
    cy: float
    radius: float
    start_deg: float = 0.0
    end_deg: float = 360.0
    flatness: float = 1.0
    tilt_deg: float = 0.0
    is_full: bool = True


@dataclass(frozen=True, slots=True)
class RawPoint:
    pen: PenState
    line_no: int
    x: float
    y: float
    marker: tuple[float, ...] = ()
    """矢印などの点マーカーの (倍率, 角度, コード)。通常の点は空。"""


@dataclass(frozen=True, slots=True)
class RawText:
    pen: PenState
    line_no: int
    record: str
    """ch=横書き, cv=縦書き, cs=寸法値 など。"""
    x: float
    y: float
    dx: float
    dy: float
    """(dx, dy) は文字の向き。終点の座標ではない。"""
    text: str
    style: TextStyle | None
    font: str | None


@dataclass(frozen=True, slots=True)
class RawSolid:
    pen: PenState
    line_no: int
    record: str
    """sl / sc / se / so / sg"""
    values: tuple[float, ...]
    """レコードの数値をそのまま持つ。sc 以降の角度はラジアン。"""


@dataclass(frozen=True, slots=True)
class RawBlock:
    """ブロックの配置。中身の図形は渡されない。"""

    pen: PenState
    line_no: int
    x: float
    y: float
    name: str


Raw2DEntity: TypeAlias = RawLine | RawArc | RawPoint | RawText | RawSolid | RawBlock


@dataclass(frozen=True, slots=True)
class PickedPoint:
    """利用者が画面で指示した点（hp）。"""

    label: str
    x: float
    y: float


@dataclass(slots=True)
class DrawingHeader:
    axis_angle: float = 0.0
    scales: tuple[float, ...] = ()
    """レイヤグループ0..15の縮尺の分母。"""
    text_widths: tuple[float, ...] = ()
    text_heights: tuple[float, ...] = ()
    text_spacings: tuple[float, ...] = ()
    text_colors: tuple[float, ...] = ()
    selection_range: tuple[float, ...] = ()
    """範囲選択の始点と終点（hn）。図形の外接範囲ではない。"""
    drawing_file: str | None = None
    picked_points: list[PickedPoint] = field(default_factory=list)


@dataclass(slots=True)
class RawDrawing:
    header: DrawingHeader = field(default_factory=DrawingHeader)
    entities: list[Raw2DEntity] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
