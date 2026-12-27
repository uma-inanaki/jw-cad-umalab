"""幾何ハッシュ。図形に ID が無いので、形とレイヤから識別子を作る（docs/03 6.2）。"""

from __future__ import annotations

import base64
import hashlib
import math

from jw3d.model.raw import Raw2DEntity, RawArc, RawBlock, RawLine, RawPoint, RawSolid, RawText

DEFAULT_QUANTUM_MM = 0.5
ANGLE_QUANTUM_DEG = 0.01
RATIO_QUANTUM = 0.0001
KEY_LENGTH = 10
KEY_PREFIX = "JW3D-"


def geo_key(entity: Raw2DEntity, quantum_mm: float = DEFAULT_QUANTUM_MM) -> str:
    """同じレイヤの同じ形なら、描いた向きによらず同じキーを返す。"""
    if quantum_mm <= 0:
        raise ValueError("quantum_mm は正の数にしてください")
    pen = entity.pen
    parts = _shape(entity, quantum_mm)
    source = "|".join([parts[0], str(pen.layer_group), str(pen.layer), *parts[1:]])
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return KEY_PREFIX + base64.b32encode(digest).decode("ascii")[:KEY_LENGTH]


def _q(value: float, quantum: float) -> int:
    return math.floor(value / quantum + 0.5)


def _shape(entity: Raw2DEntity, q: float) -> list[str]:
    match entity:
        case RawLine():
            ends = sorted(
                [(_q(entity.x1, q), _q(entity.y1, q)), (_q(entity.x2, q), _q(entity.y2, q))]
            )
            return ["line", *(f"{x},{y}" for x, y in ends)]
        case RawArc():
            angles = (
                ["full"]
                if entity.is_full
                else [
                    str(_q(entity.start_deg % 360.0, ANGLE_QUANTUM_DEG)),
                    str(_q(entity.end_deg % 360.0, ANGLE_QUANTUM_DEG)),
                ]
            )
            return [
                "arc",
                f"{_q(entity.cx, q)},{_q(entity.cy, q)}",
                str(_q(entity.radius, q)),
                *angles,
                str(_q(entity.flatness, RATIO_QUANTUM)),
                str(_q(entity.tilt_deg, ANGLE_QUANTUM_DEG)),
            ]
        case RawPoint():
            return ["point", f"{_q(entity.x, q)},{_q(entity.y, q)}"]
        case RawText():
            return ["text", f"{_q(entity.x, q)},{_q(entity.y, q)}", entity.text]
        case RawSolid():
            # 数値の意味（長さ・角度・比）が種類で違うため、丸めずに使う。
            return ["solid", entity.record, *(repr(v) for v in entity.values)]
        case RawBlock():
            return ["block", f"{_q(entity.x, q)},{_q(entity.y, q)}", entity.name]
