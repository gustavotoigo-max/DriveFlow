"""Folha de estilo (QSS) do padrão de janela, gerada a partir da marca.

Nomes de objeto usados pelo padrão (setObjectName):
- rótulos: tituloPagina, tituloDialogo, subtitulo, rotuloSecao, dica, secundario, mono
- botões: primario (ação principal), perigo (apagar), link
- áreas: cartao, log
Tudo o mais (QPushButton, QLineEdit, QComboBox, QProgressBar, QTableView...) já sai no padrão.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from ._qt import QtGui, QtWidgets, familias_de_fonte

from .marca import Marca, carregar, pasta_recursos


def rgba(hex_cor: str, alfa: float) -> str:
    c = QtGui.QColor(hex_cor)
    return f"rgba({c.red()},{c.green()},{c.blue()},{int(alfa * 255)})"


def carregar_fontes(m: Marca) -> None:
    """Fontes da marca embutidas no pacote (a Datarestore usa IBM Plex e Montserrat)."""
    pasta = pasta_recursos() / m.id / "fontes"
    if pasta.is_dir():
        for arquivo in sorted(pasta.glob("*.ttf")):
            QtGui.QFontDatabase.addApplicationFont(str(arquivo))


def familia(nome: str) -> str:
    """Primeira fonte disponível: a da marca ou Segoe UI."""
    return nome if nome in familias_de_fonte() else "Segoe UI"


def glifos(m: Marca) -> dict[str, str]:
    """Marca de seleção, ponto da opção e seta da lista nas cores da marca. A folha de estilo só aceita
    imagem em arquivo: os SVG ficam na pasta temporária, um conjunto por marca e modo."""
    pasta = Path(tempfile.gettempdir()) / f"marca-ui-{m.id}-{'escuro' if m.escuro else 'claro'}"
    traco = 'fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.7"'
    desenhos = {"marca": f'<path d="M5 12l5 5 9-10" stroke="#FFFFFF" {traco}/>',
                "ponto": '<circle cx="12" cy="12" r="5" fill="#FFFFFF"/>',
                "seta": f'<path d="M6 9l6 6 6-6" stroke="{m.cores["texto-suave"]}" {traco}/>'}
    caminhos = {}
    for nome, corpo in desenhos.items():
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">{corpo}</svg>'
        arquivo = pasta / f"{nome}.svg"
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            if not arquivo.is_file() or arquivo.read_text(encoding="utf-8") != svg:
                arquivo.write_text(svg, encoding="utf-8")
        except OSError:                                   # sem a imagem, o Qt mostra só a cor de fundo
            pass
        caminhos[nome] = arquivo.as_posix()
    return caminhos


def folha_de_estilo(m: Marca) -> str:
    c, k = m.cores, m.comum
    t = k["texto"]
    ctrl = k["controles"]["altura"]
    ui, tit, mono = familia(m.fonte_interface), familia(m.fonte_titulos), familia(m.fonte_mono)
    rc, rk = m.raio_controle, m.raio_cartao
    g0, g1 = c["degrade"]
    g = glifos(m)
    return f"""
    QWidget {{ font-family: "{ui}"; font-size: {t['corpo'][0]}px; color: {c['texto']}; }}
    #fundo, QMainWindow, QDialog {{ background: {c['fundo']}; }}
    QToolTip {{ background: {c['cabecalho']}; color: #FFFFFF; border: 0; padding: 6px 8px; }}

    #tituloPagina {{ font-family: "{tit}"; font-size: {t['titulo-pagina'][0]}px; font-weight: 600; }}
    #tituloDialogo {{ font-family: "{tit}"; font-size: {t['titulo-dialogo'][0]}px; font-weight: 600; }}
    #subtitulo {{ font-size: {t['subtitulo'][0]}px; color: {c['texto-suave']}; }}
    #rotuloSecao {{ font-size: {t['rotulo-secao'][0]}px; font-weight: 600; color: {c['texto-suave']}; letter-spacing: 1px; }}
    #secundario {{ font-size: {t['secundario'][0]}px; color: {c['texto-suave']}; }}
    #dica {{ font-size: {t['dica'][0]}px; color: {c['texto-suave']}; }}
    #mono {{ font-family: "{mono}"; }}

    #cartao {{ background: {c['superficie']}; border: 1px solid {c['borda']}; border-radius: {rk}px; }}
    #cartao QLabel {{ background: transparent; }}

    QPushButton {{
        min-height: {ctrl - 2}px; max-height: {ctrl - 2}px; min-width: {ctrl_largura(m)}px; padding: 0 16px;
        border-radius: {rc}px; font-size: {t['rotulo-e-botao'][0]}px; font-weight: 600;
        background: {c['superficie']}; color: {c['texto']}; border: 1px solid {c['borda-campo']};
    }}
    QPushButton:hover {{ border-color: {c['acao']}; color: {c['acao']}; }}
    QPushButton:pressed {{ background: {c['fundo']}; }}
    QPushButton:disabled {{ color: {rgba(c['texto'], 0.45)}; border-color: {rgba(c['borda-campo'], 0.45)}; }}
    QPushButton#primario {{ background: {c['acao']}; color: #FFFFFF; border-color: {c['acao']}; }}
    QPushButton#primario:hover {{ background: {c['acao-hover']}; border-color: {c['acao-hover']}; }}
    QPushButton#primario:disabled {{ background: {rgba(c['acao'], 0.45)}; border-color: transparent; color: {rgba('#FFFFFF', 0.6)}; }}
    QPushButton#perigo {{ background: {c['erro']}; color: #FFFFFF; border-color: {c['erro']}; }}
    QPushButton#link {{ min-width: 0; padding: 0 4px; border: 0; background: transparent; color: {c['acao']}; font-weight: 400; }}
    QPushButton#link:hover {{ text-decoration: underline; }}

    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
        min-height: {ctrl - 2}px; max-height: {ctrl - 2}px; padding: 0 10px;
        background: {c['superficie']}; border: 1px solid {c['borda-campo']}; border-radius: {rc}px;
        selection-background-color: {c['acao']};
    }}
    QPlainTextEdit, QTextEdit, QListView, QTreeView, QTableView {{
        background: {c['superficie']}; border: 1px solid {c['borda']}; border-radius: {rc}px;
        selection-background-color: {rgba(c['acao'], 0.18)}; selection-color: {c['texto']};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border: 2px solid {c['acao']}; }}
    QComboBox::drop-down {{ border: 0; width: 28px; }}
    QComboBox::down-arrow {{ image: url({g['seta']}); width: 14px; height: 14px; }}

    QHeaderView::section {{
        min-height: {k['tabela']['cabecalho']}px; padding: 0 10px; border: 0; border-bottom: 1px solid {c['borda']};
        background: {c['superficie']}; color: {c['texto-suave']}; font-weight: 600; font-size: {t['secundario'][0]}px;
    }}
    QTableView {{ font-size: {t['tabela'][0]}px; gridline-color: {c['borda']}; }}

    QCheckBox, QRadioButton {{ spacing: 8px; }}
    QCheckBox::indicator, QRadioButton::indicator {{
        width: 16px; height: 16px; border: 1px solid {c['borda-campo']}; background: {c['superficie']};
    }}
    QCheckBox::indicator {{ border-radius: 5px; }}
    QRadioButton::indicator {{ border-radius: 9px; }}
    QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {c['acao']}; }}
    QCheckBox::indicator:checked {{ background: {c['acao']}; border-color: {c['acao']}; image: url({g['marca']}); }}
    QRadioButton::indicator:checked {{ background: {c['acao']}; border-color: {c['acao']}; image: url({g['ponto']}); }}
    QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {c['fundo']}; border-color: {c['borda']}; }}
    QCheckBox::indicator:checked:disabled, QRadioButton::indicator:checked:disabled {{
        background: {rgba(c['acao'], 0.45)}; border-color: transparent; }}

    QProgressBar {{
        min-height: {k['barra-de-progresso']['altura']}px; max-height: {k['barra-de-progresso']['altura']}px;
        background: {c['borda']}; border: 0; border-radius: {k['barra-de-progresso']['raio']}px; text-align: center; color: transparent;
    }}
    QProgressBar::chunk {{ border-radius: {k['barra-de-progresso']['raio']}px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {g0}, stop:1 {g1}); }}

    #log {{ background: {c['cabecalho']}; color: #E6ECF5; border: 0; border-radius: {rc}px;
        padding: {k['log']['padding']}px; font-family: "{mono}"; font-size: {k['log']['tamanho']}px; }}

    QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['borda-campo']}; border-radius: 3px; min-height: 32px; }}
    QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {c['borda-campo']}; border-radius: 3px; min-width: 32px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    """


def paleta(m: Marca) -> QtGui.QPalette:
    """Paleta do Fusion nas cores da marca: caixas de marcar, listas e menus que a folha de estilo não
    desenha seguem o tema (no escuro, sem quadrados brancos)."""
    c = m.cores
    P = QtGui.QPalette
    p = QtGui.QPalette()
    cor = QtGui.QColor
    for papel, nome in ((P.Window, "fundo"), (P.Base, "superficie"), (P.AlternateBase, "fundo"),
                        (P.Button, "superficie"), (P.WindowText, "texto"), (P.Text, "texto"),
                        (P.ButtonText, "texto"), (P.Highlight, "acao"), (P.Link, "acao"),
                        (P.Mid, "borda-campo"), (P.Midlight, "borda"), (P.Dark, "borda-campo"),
                        (P.PlaceholderText, "texto-suave"), (P.ToolTipBase, "cabecalho")):
        p.setColor(papel, cor(c[nome]))
    p.setColor(P.HighlightedText, cor("#FFFFFF"))
    p.setColor(P.ToolTipText, cor("#FFFFFF"))
    p.setColor(P.Disabled, P.Text, cor(rgba_hex(c["texto"], c["superficie"], 0.45)))
    p.setColor(P.Disabled, P.WindowText, cor(rgba_hex(c["texto"], c["fundo"], 0.45)))
    p.setColor(P.Disabled, P.ButtonText, cor(rgba_hex(c["texto"], c["superficie"], 0.45)))
    return p


def rgba_hex(frente: str, fundo: str, alfa: float) -> str:
    """Mistura `frente` sobre `fundo` (cor sólida, para a paleta, que não aceita transparência aqui)."""
    f = [int(frente[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(fundo[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * alfa + y * (1 - alfa)):02X}" for x, y in zip(f, b))


def ctrl_largura(m: Marca) -> int:
    return m.comum["controles"]["botao-largura-minima"] - 34  # QSS soma o padding horizontal (16 + 16 + borda)


def tema_do_sistema_escuro() -> bool:
    """Windows: lê AppsUseLightTheme. Em outros sistemas, claro."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as chave:
            return winreg.QueryValueEx(chave, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def aplicar_tema(app: QtWidgets.QApplication, escuro: bool | None = None, marca: str | None = None) -> Marca:
    """Aplica a marca da compilação. `escuro=None` segue o Windows."""
    if escuro is None:
        escuro = tema_do_sistema_escuro()
    m = carregar(marca, escuro)
    carregar_fontes(m)
    app.setStyle("Fusion")
    app.setPalette(paleta(m))
    fonte = QtGui.QFont(familia(m.fonte_interface))
    fonte.setPixelSize(m.comum["texto"]["corpo"][0])
    app.setFont(fonte)
    app.setStyleSheet(folha_de_estilo(m))
    if m.icone.is_file():
        app.setWindowIcon(QtGui.QIcon(str(m.icone)))
    return m
