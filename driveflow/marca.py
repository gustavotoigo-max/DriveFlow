"""DriveFlow nas duas marcas: Nexotool (site Nexotool, licença por cupom) e Datarestore.

As duas fazem exatamente o mesmo; muda só a identidade visual e o canal de atualização:
- Nexotool: atualização assinada pelo site (faixa de atualização do padrão) e licença do site.
- Datarestore: abre livre e continua atualizando pelos releases deste repositório (updater.py).
A marca é fixada na compilação (Compilar.bat <marca>); no desenvolvimento vale a variável MARCA.
"""
import sys
from pathlib import Path

PROGRAMA = 'DriveFlow'
EXECUTAVEL = 'DriveFlow'
PRODUTO = 'driveflow'  # id do produto no site Nexotool (licença)


def icone_do_programa(id_marca):
    """icones/<marca>.ico, também dentro do executável."""
    for raiz in (Path(getattr(sys, '_MEIPASS', '')), Path(__file__).resolve().parents[1]):
        arquivo = raiz / 'icones' / f'{id_marca}.ico'
        if arquivo.is_file():
            return arquivo
    return None


def usa_atualizador_proprio(id_marca):
    """A Datarestore atualiza pelos releases do repositório DriveFlow; a Nexotool, pelo site."""
    return id_marca == 'datarestore'


def canal_de_atualizacao(id_marca):
    """Canal do padrão (faixa de atualização) só na Nexotool."""
    if id_marca != 'nexotool':
        return None
    from marca_ui import Canal
    return Canal.da_marca(id_marca, EXECUTAVEL)
