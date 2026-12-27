"""コマンドの入口。"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from jw3d.io.jwc_temp_reader import read_jwc_temp
from jw3d.model.geokey import geo_key
from jw3d.model.raw import RawDrawing


def raw_to_dict(drawing: RawDrawing) -> dict[str, Any]:
    return {
        "header": asdict(drawing.header),
        "entities": [
            {"type": type(e).__name__, "geo_key": geo_key(e), **asdict(e)}
            for e in drawing.entities
        ],
        "diagnostics": [asdict(d) for d in drawing.diagnostics],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jw3d")
    modes = parser.add_subparsers(dest="mode", required=True)
    dump = modes.add_parser("dump", help="読み取った図形を JSON で表示する（図面は変更しない）")
    dump.add_argument("--temp", type=Path, required=True, help="JWC_TEMP.TXT の場所")
    args = parser.parse_args(argv)

    try:
        drawing = read_jwc_temp(args.temp)
    except OSError as error:
        print(f"ファイルを読めません: {args.temp} ({error.strerror})", file=sys.stderr)
        return 1
    # Windows の端末や転送先の文字コードに左右されないよう、UTF-8 で書く。
    output = json.dumps(raw_to_dict(drawing), ensure_ascii=False, indent=2) + "\n"
    sys.stdout.buffer.write(output.encode("utf-8"))
    return 0
