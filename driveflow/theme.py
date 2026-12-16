"""Cores e estilo do DriveFlow sobre o padrão de janela (marca_ui).

A marca (Nexotool ou Datarestore) é fixada na compilação e claro/escuro segue o Windows,
como em todos os programas das duas marcas. O padrão já estiliza botões, campos, listas,
barras de rolagem, cabeçalho, menu lateral e rodapé; aqui ficam só os detalhes próprios do
DriveFlow (métricas, fila, gráficos, janelas internas), sempre nas cores da marca.
"""
from pathlib import Path

from marca_ui import aplicar_tema, carregar
from marca_ui.tema import familia, rgba, rgba_hex

_marca = None


def marca():
    """Marca aplicada por aplicar(); antes dela, a da compilação no tema claro."""
    global _marca
    if _marca is None:
        _marca = carregar()
    return _marca


def aplicar(app, escuro=None):
    """Aplica o padrão da marca e os detalhes do DriveFlow. `escuro=None` segue o Windows."""
    global _marca
    _marca = aplicar_tema(app, escuro=escuro)
    app.setStyleSheet(app.styleSheet() + stylesheet())
    return _marca


def _clarear(cor, fundo, quanto):
    return rgba_hex(cor, fundo, quanto)


def palette(_theme=None):
    """Cores do DriveFlow derivadas da marca (o argumento antigo do tema é ignorado)."""
    m = marca()
    c = m.cores
    sup, fundo = c['superficie'], c['fundo']
    return dict(
        bg=fundo, surface=sup, alt=_clarear(c['texto'], sup, .03), border=c['borda'], strong=c['borda-campo'],
        hover_border=_clarear(c['texto-suave'], sup, .6), text=c['texto'], muted=c['texto-suave'],
        subtle=c['texto-suave'], disabled=_clarear(c['texto'], sup, .45), disabled_fill=c['borda'],
        accent=c['acao'], accent_hover=c['acao-hover'], accent_pressed=c['acao-hover'],
        soft=_clarear(c['acao'], sup, .10), selection=_clarear(c['acao'], sup, .20),
        success=c['sucesso'], danger=c['erro'], warning=c['aviso'], scroll=c['borda-campo'],
        navy=c['cabecalho'], navy2=_clarear('#FFFFFF', c['cabecalho'], .08), navy3=_clarear('#FFFFFF', c['cabecalho'], .16),
        on_navy='#FFFFFF', on_navy_muted='#CBD5E1', cyan=c['degrade'][1],
        # Barra concluída: verde-azulado, diferente da barra em andamento.
        done_start='#0D9488', done_end='#2DD4BF',
    )


def stylesheet(_theme=None):
    m = marca()
    c, k = palette(), m.comum
    t = k['texto']
    tit = familia(m.fonte_titulos)
    rc, rk = m.raio_controle, m.raio_cartao
    g0, g1 = m.cores['degrade']
    check = (Path(__file__).resolve().parents[1] / 'check.svg').as_posix()
    chevron = (Path(__file__).resolve().parents[1] / 'chevron.svg').as_posix()
    return f'''
        QLabel {{ background: transparent; }}
        QLabel#title {{ font-family: "{tit}"; font-size: {t['titulo-pagina'][0]}px; font-weight: 600; }}
        QLabel#muted {{ color: {c['muted']}; }}
        QLabel#infoTip {{ color: {c['accent']}; font-size: 15px; font-weight: 600; }}
        QLabel#section {{ font-size: {t['rotulo-e-botao'][0] + 1}px; font-weight: 600; }}
        QLabel#stat {{ font-family: "{tit}"; font-size: 20px; font-weight: 600; color: {c['accent']}; }}
        QLabel#statLabel {{ color: {c['subtle']}; font-size: {t['rotulo-secao'][0]}px; font-weight: 600; letter-spacing: 1px; }}
        #cabecalho QLabel#account {{ color: {c['on_navy_muted']}; font-size: {t['secundario'][0]}px; }}
        QPushButton#navyButton {{ background: {c['navy2']}; color: {c['on_navy']}; border: 1px solid {c['navy3']};
            min-height: 26px; max-height: 26px; min-width: 0; padding: 0 12px; font-size: {t['secundario'][0]}px; }}
        QPushButton#navyButton:hover {{ background: {c['navy3']}; color: {c['on_navy']}; }}
        QFrame#stats, QFrame#panel {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: {rk}px; }}
        QFrame#statDivider {{ background: {c['border']}; border: none; }}
        QFrame#panel QWidget#panelBody, QFrame#panel QLabel {{ background: transparent; }}
        QPushButton#iconButton {{ min-width: 0; min-height: 0; max-height: 1000px; padding: 0; }}
        QWidget#queueCell {{ background: transparent; }}
        QPushButton#rowControl {{ min-width: 0; min-height: 0; max-height: 1000px; background: transparent;
            border: 1px solid transparent; padding: 4px; border-radius: {rc}px; }}
        QPushButton#rowControl:hover {{ background: {c['soft']}; border-color: {c['selection']}; }}
        QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
        QComboBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border']};
            selection-background-color: {c['soft']}; selection-color: {c['text']}; }}
        QTreeView, QTableWidget, QListWidget {{ alternate-background-color: {c['alt']}; gridline-color: {c['border']}; outline: none; }}
        QTreeView::item, QListWidget::item {{ min-height: 30px; padding: 3px; }}
        QTableWidget::item {{ padding: 8px; }}
        QTableView::indicator, QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {c['strong']};
            background: {c['surface']}; border-radius: 4px; }}
        QCheckBox::indicator:checked, QTableView::indicator:checked {{ background: {c['accent']}; border: 1px solid {c['accent']};
            image: url("{check}"); }}
        QCheckBox::indicator:hover {{ border: 1px solid {c['accent']}; }}
        QCheckBox {{ background: transparent; }}
        QScrollArea {{ border: none; }}
        /* Barras da fila: mais altas que as do padrão, com o percentual dentro (desenho próprio). */
        SmoothProgressBar {{ min-height: 20px; max-height: 20px; background: transparent; }}
        QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; padding: 4px; }}
        QMenu::item {{ padding: 6px 18px; border-radius: {rc}px; }}
        QMenu::item:selected {{ background: {c['soft']}; color: {c['text']}; }}
        QSplitter::handle {{ background: transparent; height: 12px; width: 12px; }}
        QFrame#titleBar {{ background: {c['navy']}; }}
        QFrame#titleBar QLabel {{ color: {c['on_navy']}; }}
        QLabel#appName {{ font-size: {t['rotulo-e-botao'][0]}px; font-weight: 600; }}
        QFrame#accentLine {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {g0}, stop:1 {g1}); border: none; }}
        QPushButton#caption, QPushButton#captionClose {{ background: transparent; color: {c['on_navy']}; border: none; border-radius: 0;
            padding: 0; min-width: 46px; max-width: 46px; min-height: 0; max-height: 1000px;
            font-family: 'Segoe Fluent Icons', 'Segoe MDL2 Assets'; font-size: 10px; }}
        QPushButton#caption:hover {{ background: {c['navy3']}; }}
        QPushButton#captionClose:hover {{ background: {m.cores['erro']}; color: #FFFFFF; }}
        QToolTip {{ background: {c['navy']}; color: {c['on_navy']}; border: 0; padding: 6px 8px; }}
    '''
