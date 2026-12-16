"""Escolha da marca (Nexotool ou Datarestore) e leitura do padrão de janela.

A marca é fixada na compilação: o script de build grava `_marca_build.py` com
`MARCA = "nexotool"` ou `MARCA = "datarestore"`. Durante o desenvolvimento, sem esse
arquivo, vale a variável de ambiente `MARCA` (padrão: nexotool). O usuário final não
tem como trocar a marca.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

MARCAS = ("nexotool", "datarestore")
NOMES = {"nexotool": "Nexotool", "datarestore": "Datarestore"}


def pasta_recursos() -> Path:
    """Pasta `recursos/` do pacote, também dentro do executável do PyInstaller."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidata = Path(base) / "marca_ui" / "recursos"
        if candidata.is_dir():
            return candidata
    return Path(__file__).resolve().parent / "recursos"


def marca_atual() -> str:
    try:
        from ._marca_build import MARCA  # gravado pelo build
    except ImportError:
        MARCA = os.environ.get("MARCA", "nexotool")
    marca = str(MARCA).strip().lower()
    if marca not in MARCAS:
        raise ValueError(f"Marca desconhecida: {MARCA!r}. Use {' ou '.join(MARCAS)}.")
    return marca


@lru_cache(maxsize=1)
def padrao() -> dict:
    with open(pasta_recursos() / "padrao-janela.json", encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class Marca:
    """Tudo que a tela precisa saber da marca, já resolvido para o tema (claro/escuro)."""

    id: str
    nome: str
    escuro: bool
    cores: dict
    fonte_interface: str
    fonte_titulos: str
    fonte_mono: str
    raio_controle: int
    raio_cartao: int
    raio_dialogo: int
    sombra_cartao: bool
    comum: dict = field(repr=False)

    @property
    def pasta(self) -> Path:
        return pasta_recursos() / self.id

    @property
    def logo_cabecalho(self) -> Path:
        return self.pasta / "logo-cabecalho.svg"

    @property
    def icone(self) -> Path:
        return self.pasta / "icone.ico"


def carregar(marca: str | None = None, escuro: bool = False) -> Marca:
    marca = marca or marca_atual()
    p = padrao()
    m = p["marcas"][marca]
    return Marca(
        id=marca,
        nome=NOMES[marca],
        escuro=escuro,
        cores=dict(m["escuro" if escuro else "claro"]),
        fonte_interface=m["fonte-interface"][0],
        fonte_titulos=m["fonte-titulos"][0],
        fonte_mono=m["fonte-mono"][0],
        raio_controle=m["raio-controle"],
        raio_cartao=m["raio-cartao"],
        raio_dialogo=m["raio-dialogo"],
        sombra_cartao=bool(m["sombra-cartao"]),
        comum=p["comum"],
    )
