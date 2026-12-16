"""Ligação Qt da biblioteca: PyQt5 ou PySide6, a mesma que o programa usa.

Ordem: variável MARCA_UI_QT (pyqt5 | pyside6), a ligação já importada pelo programa,
PyQt5 instalado, PySide6. Assim um programa PySide6 (ex.: DriveFlow) e um PyQt5
(ex.: Gerador de Listagem) usam o mesmo padrão de janela sem misturar ligações.
"""
from __future__ import annotations

import os
import sys


def _escolher() -> str:
    pedido = os.environ.get("MARCA_UI_QT", "").strip().lower()
    if pedido in ("pyqt5", "pyside6"):
        return pedido
    if "PySide6" in sys.modules and "PyQt5" not in sys.modules:
        return "pyside6"
    if "PyQt5" in sys.modules:
        return "pyqt5"
    try:
        import PyQt5  # noqa: F401
        return "pyqt5"
    except ImportError:
        return "pyside6"


LIGACAO = _escolher()

if LIGACAO == "pyside6":
    from PySide6 import QtCore, QtGui, QtSvg, QtWidgets

    Signal = QtCore.Signal
else:
    from PyQt5 import QtCore, QtGui, QtSvg, QtWidgets

    Signal = QtCore.pyqtSignal


def pos_global(evento) -> QtCore.QPoint:
    """Posição do mouse na tela (Qt 6: globalPosition; Qt 5: globalPos)."""
    if hasattr(evento, "globalPosition"):
        return evento.globalPosition().toPoint()
    return evento.globalPos()


def familias_de_fonte() -> list[str]:
    if LIGACAO == "pyside6":
        return QtGui.QFontDatabase.families()
    return QtGui.QFontDatabase().families()


__all__ = ["LIGACAO", "QtCore", "QtGui", "QtSvg", "QtWidgets", "Signal", "pos_global", "familias_de_fonte"]
