"""CP932 の安全な読み込み。"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DecodedLine:
    line_no: int
    text: str
    had_error: bool


def decode_cp932_lines(data: bytes) -> Iterator[DecodedLine]:
    """1行ずつ復号する。読めないバイトは置き換え、その行に印を付ける。

    CP932 の2バイト目に 0x0A は現れないので、復号の前に改行で分けてよい。
    """
    lines = data.split(b"\n")
    if lines and lines[-1] in (b"", b"\x1a"):  # 0x1A は DOS のファイル終端
        lines.pop()
    for line_no, raw in enumerate(lines, start=1):
        raw = raw.removesuffix(b"\r")
        try:
            yield DecodedLine(line_no, raw.decode("cp932"), False)
        except UnicodeDecodeError:
            yield DecodedLine(line_no, raw.decode("cp932", errors="replace"), True)
