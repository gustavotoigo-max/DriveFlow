"""Padrão de janela Nexotool / Datarestore para PyQt5 ou PySide6 (ver padrao/PADRAO-DE-JANELA.md).

A marca vem da compilação (`_marca_build.py`) ou, no desenvolvimento, da variável MARCA.
"""
from .atualizacao import Canal
from .janela import Cartao, Formulario, JanelaPadrao
from .marca import MARCAS, Marca, carregar, marca_atual
from .tema import aplicar_tema

__all__ = ["Canal", "Cartao", "Formulario", "JanelaPadrao", "MARCAS", "Marca", "aplicar_tema", "carregar", "marca_atual"]
__version__ = "1.0.0"
