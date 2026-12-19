"""Padrão de janela Nexotool / Datarestore para PyQt5 ou PySide6 (ver padrao/PADRAO-DE-JANELA.md).

A marca vem da compilação (`_marca_build.py`) ou, no desenvolvimento, da variável MARCA.
"""
import os as _os
import sys as _sys

if "__compiled__" in globals():  # executável gerado pelo Nuitka (versão Nexotool dos programas Python)
    # O resto do código (atualização, caminhos) trata `sys.frozen` como "executável publicado", como no PyInstaller.
    _sys.frozen = True
    if getattr(__compiled__, "original_argv0", None):  # noqa: F821  (onefile: roda de uma pasta temporária)
        # sys.executable aponta para a cópia temporária; o .exe de verdade (o que se atualiza) é o original.
        _exe = _os.path.abspath(_sys.argv[0])
        _sys.executable = _exe if _exe.lower().endswith(".exe") else _exe + ".exe"

from .atualizacao import Canal
from .janela import Cartao, Formulario, JanelaPadrao
from .marca import MARCAS, Marca, carregar, marca_atual
from .tema import aplicar_tema

__all__ = ["Canal", "Cartao", "Formulario", "JanelaPadrao", "MARCAS", "Marca", "aplicar_tema", "carregar", "marca_atual"]
__version__ = "1.0.0"
