#!/usr/bin/env python3
"""Convert Thunderstore inbox entries into local note files.

Usage (from this repository root):

    python3 run.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_convert():
    convert_path = Path(__file__).resolve().parent / "11-buildup" / "convert.py"
    spec = importlib.util.spec_from_file_location("ts_to_md_convert", convert_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {convert_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    if len(sys.argv) > 1:
        print("不要传参数。在仓库根目录执行：python3 run.py")
        return 2
    return _load_convert().main()


if __name__ == "__main__":
    raise SystemExit(main())
