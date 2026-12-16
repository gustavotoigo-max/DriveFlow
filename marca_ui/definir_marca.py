"""Grava a marca da compilação: `python -m marca_ui.definir_marca nexotool` (rode antes do PyInstaller)."""
import sys
from pathlib import Path

from .marca import MARCAS


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in MARCAS:
        print(f"uso: python -m marca_ui.definir_marca {{{'|'.join(MARCAS)}}}", file=sys.stderr)
        return 2
    (Path(__file__).resolve().parent / "_marca_build.py").write_text(f'MARCA = "{argv[0]}"\n', encoding="utf-8")
    print(f"marca da compilação: {argv[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
