"""Janela padrão (PADRAO-DE-JANELA.md) para PyQt5 ou PySide6, nas marcas Nexotool e Datarestore.

    from marca_ui import aplicar_tema, JanelaPadrao, Cartao
    app = QtWidgets.QApplication(sys.argv)
    marca = aplicar_tema(app)
    janela = JanelaPadrao(marca, programa="Gerador de Listagem", versao="1.4.0",
                          canal=Canal.da_marca(marca.id, "GeradorListagem", "gustavotoigo-max/GeradorListagem-download"))
    janela.conteudo.addWidget(Cartao())
    janela.show()

Estrutura: cabeçalho (logotipo + nome) → linha degradê → faixa de atualização →
[menu lateral] + conteúdo → rodapé. Sem a barra do Windows ("borda infinita").
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from ._qt import QtCore, QtGui, QtSvg, QtWidgets, Signal, pos_global

from . import atualizacao, licenca
from .marca import Marca
from .tema import rgba


# ------------------------------------------------------------------ peças pequenas
class LinhaDegrade(QtWidgets.QWidget):
    def __init__(self, marca: Marca, altura: int, parent=None):
        super().__init__(parent)
        self._c = marca.cores["degrade"]
        self.setFixedHeight(altura)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        g = QtGui.QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QtGui.QColor(self._c[0]))
        g.setColorAt(1, QtGui.QColor(self._c[1]))
        p.fillRect(self.rect(), g)


class Logotipo(QtWidgets.QWidget):
    """SVG da marca com altura fixa, nítido em qualquer zoom do Windows."""

    def __init__(self, caminho, altura: int, parent=None):
        super().__init__(parent)
        self._svg = QtSvg.QSvgRenderer(str(caminho), self)
        tam = self._svg.defaultSize()
        largura = round(altura * tam.width() / max(1, tam.height()))
        self.setFixedSize(largura, altura)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        self._svg.render(p, QtCore.QRectF(self.rect()))


class BotaoJanela(QtWidgets.QAbstractButton):
    """Minimizar / maximizar / restaurar / fechar, desenhados com traço fino branco."""

    DICAS = {"min": "Minimizar", "max": "Maximizar", "restaurar": "Restaurar", "fechar": "Fechar"}

    def __init__(self, tipo: str, marca: Marca, parent=None):
        super().__init__(parent)
        b = marca.comum["cabecalho"]["botoes-janela"]
        self.tipo, self._erro, self._icone, self._traco = tipo, marca.cores["erro"], b["icone"], b["traco"]
        self.setFixedSize(b["largura"], b["altura"])
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setAttribute(QtCore.Qt.WA_Hover, True)
        self.setToolTip(self.DICAS[tipo])

    def definir_tipo(self, tipo: str):
        self.tipo = tipo
        self.setToolTip(self.DICAS[tipo])
        self.update()

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        ativo, apertado = self.underMouse(), self.isDown()
        if self.tipo == "fechar" and (ativo or apertado):
            cor = QtGui.QColor(self._erro)
            p.fillRect(self.rect(), cor.darker(115) if apertado else cor)
        elif ativo or apertado:
            p.fillRect(self.rect(), QtGui.QColor(255, 255, 255, 46 if apertado else 26))
        p.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), self._traco, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
        cx, cy, m = self.width() / 2, self.height() / 2, self._icone / 2
        P, R = QtCore.QPointF, QtCore.QRectF
        if self.tipo == "min":
            p.drawLine(P(cx - m, cy), P(cx + m, cy))
        elif self.tipo == "max":
            p.drawRoundedRect(R(cx - m, cy - m, 2 * m, 2 * m), 1.5, 1.5)
        elif self.tipo == "restaurar":
            p.drawRoundedRect(R(cx - m, cy - m + 2, 2 * m - 2, 2 * m - 2), 1.5, 1.5)
            p.drawPolyline(QtGui.QPolygonF([P(cx - m + 2, cy - m), P(cx + m, cy - m), P(cx + m, cy + m - 2)]))
        else:
            p.drawLine(P(cx - m, cy - m), P(cx + m, cy + m))
            p.drawLine(P(cx + m, cy - m), P(cx - m, cy + m))


class Cartao(QtWidgets.QFrame):
    """Cartão do padrão (padding 20). Na Datarestore ganha a sombra azul-marinho suave."""

    def __init__(self, marca: Marca, titulo: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("cartao")
        pad = marca.comum["cartao"]["padding"]
        self.layout_ = QtWidgets.QVBoxLayout(self)
        self.layout_.setContentsMargins(pad, pad, pad, pad)
        self.layout_.setSpacing(marca.comum["formulario"]["entre-linhas"])
        if titulo:
            rotulo = QtWidgets.QLabel(titulo.upper(), objectName="rotuloSecao")
            self.layout_.addWidget(rotulo)
        if marca.sombra_cartao:
            sombra = QtWidgets.QGraphicsDropShadowEffect(self)
            sombra.setBlurRadius(28)
            sombra.setOffset(0, 4)
            sombra.setColor(QtGui.QColor(3, 35, 92, 26))
            self.setGraphicsEffect(sombra)


class Formulario(QtWidgets.QGridLayout):
    """Formulário do padrão: coluna de rótulos de 150 px, 12 px entre linhas, rótulo centrado na altura do campo."""

    def __init__(self, marca: Marca):
        super().__init__()
        f = marca.comum["formulario"]
        self._largura = f["coluna-de-rotulos"]
        self.setHorizontalSpacing(12)
        self.setVerticalSpacing(f["entre-linhas"])
        self.setColumnStretch(1, 1)
        self.setContentsMargins(0, 0, 0, 0)

    def linha(self, rotulo: str, campo) -> None:
        r = self.rowCount()
        texto = QtWidgets.QLabel(rotulo)
        texto.setFixedWidth(self._largura)
        self.addWidget(texto, r, 0, QtCore.Qt.AlignVCenter)
        if isinstance(campo, QtWidgets.QLayout):
            self.addLayout(campo, r, 1)
        else:
            self.addWidget(campo, r, 1)


# ------------------------------------------------------------------ cabeçalho
class Cabecalho(QtWidgets.QFrame):
    """Cabeçalho escuro de borda a borda; faz o papel da barra de título."""

    def __init__(self, janela: QtWidgets.QWidget, marca: Marca, programa: str):
        super().__init__(janela)
        self._janela = janela
        self._origem = None
        k = marca.comum["cabecalho"]
        self.setObjectName("cabecalho")
        self.setFixedHeight(k["altura"])
        self.setStyleSheet(f"#cabecalho {{ background: {marca.cores['cabecalho']}; }}"
                           "#cabecalho QLabel { color: #FFFFFF; background: transparent; }")
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(k["margem-esquerda"], 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(Logotipo(marca.logo_cabecalho, k["logotipo-altura"]), 0, QtCore.Qt.AlignVCenter)
        traco = QtWidgets.QFrame()
        traco.setFixedSize(1, 16)
        traco.setStyleSheet("background: rgba(255,255,255,0.28);")
        lay.addWidget(traco, 0, QtCore.Qt.AlignVCenter)
        self.nome = QtWidgets.QLabel(programa)
        self.nome.setStyleSheet(f"font-size: {marca.comum['texto']['rotulo-e-botao'][0]}px; font-weight: 600;")
        lay.addWidget(self.nome, 0, QtCore.Qt.AlignVCenter)
        self.area = QtWidgets.QHBoxLayout()  # espaço livre para ações do programa (ex.: Configurações)
        self.area.setSpacing(8)
        lay.addStretch(1)
        lay.addLayout(self.area)
        self.bt_min = BotaoJanela("min", marca)
        self.bt_max = BotaoJanela("max", marca)
        self.bt_fechar = BotaoJanela("fechar", marca)
        for b in (self.bt_min, self.bt_max, self.bt_fechar):
            lay.addWidget(b, 0, QtCore.Qt.AlignTop)
        self.bt_min.clicked.connect(janela.showMinimized)
        self.bt_max.clicked.connect(self.alternar_maximizar)
        self.bt_fechar.clicked.connect(janela.close)

    def alternar_maximizar(self):
        self._janela.showNormal() if self._janela.isMaximized() else self._janela.showMaximized()

    def atualizar_botao(self):
        self.bt_max.definir_tipo("restaurar" if self._janela.isMaximized() else "max")

    def _livre(self, pos) -> bool:
        return not isinstance(self.childAt(pos), (QtWidgets.QAbstractButton, QtWidgets.QLineEdit, QtWidgets.QComboBox))

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton and self._livre(e.pos()):
            self._origem = pos_global(e) - self._janela.frameGeometry().topLeft()
            self._clique = pos_global(e)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._origem is not None and e.buttons() & QtCore.Qt.LeftButton:
            if (pos_global(e) - self._clique).manhattanLength() < QtWidgets.QApplication.startDragDistance():
                return
            alca = self._janela.windowHandle()
            if alca is not None and alca.startSystemMove():  # Qt 5.15+: Aero Snap funciona
                self._origem = None
                return
            if not self._janela.isMaximized():
                self._janela.move(pos_global(e) - self._origem)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._origem = None
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton and self._livre(e.pos()):
            self.alternar_maximizar()
        super().mouseDoubleClickEvent(e)


# ------------------------------------------------------------------ faixa de atualização
class _Verificacao(QtCore.QObject):
    pronta = Signal(object)
    progresso = Signal(float)
    baixado = Signal(object)
    falhou = Signal(str)


class FaixaAtualizacao(QtWidgets.QFrame):
    """Faixa de 40 px que aparece só quando há versão nova. Verifica 3 s depois de abrir e a cada 6 h."""

    def __init__(self, marca: Marca, programa: str, versao: str, canal: atualizacao.Canal | None, parent=None):
        super().__init__(parent)
        k = marca.comum["faixa-de-atualizacao"]
        self._programa, self._versao, self._canal = programa, versao, canal
        self._nova: atualizacao.Versao | None = None
        self._dispensada: str | None = None
        self._ocupada = False
        self._cancelar = False
        self.sinais = _Verificacao()
        self.setObjectName("faixaAtualizacao")
        self.setFixedHeight(k["altura"])
        c = marca.cores
        self.setStyleSheet(f"#faixaAtualizacao {{ background: {rgba(c['acao'], 0.10)};"
                           f" border-bottom: 1px solid {c['borda']}; }}"
                           "#faixaAtualizacao QLabel { background: transparent; }"
                           "#faixaAtualizacao QPushButton { min-height: 26px; max-height: 26px; }")
        lay = QtWidgets.QHBoxLayout(self)
        m = marca.comum["conteudo"]["margem"]
        lay.setContentsMargins(m[3], 0, m[1], 0)
        lay.setSpacing(marca.comum["controles"]["entre-botoes"])
        self.mensagem = QtWidgets.QLabel()
        self.barra = QtWidgets.QProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setFixedWidth(160)
        self.barra.hide()
        self.bt_atualizar = QtWidgets.QPushButton("Atualizar agora", objectName="primario")
        self.bt_novidades = QtWidgets.QPushButton("O que mudou", objectName="link")
        self.bt_depois = QtWidgets.QPushButton("Depois")
        lay.addWidget(self.mensagem, 1)
        lay.addWidget(self.barra)
        for b in (self.bt_novidades, self.bt_depois, self.bt_atualizar):
            lay.addWidget(b)
        self.hide()
        self.bt_atualizar.clicked.connect(self._atualizar)
        self.bt_depois.clicked.connect(self._depois)
        self.bt_novidades.clicked.connect(self._novidades)
        self.sinais.pronta.connect(self._mostrar)
        self.sinais.progresso.connect(lambda f: self.barra.setValue(int(f * 1000)))
        self.sinais.baixado.connect(self._aplicar)
        self.sinais.falhou.connect(self._erro)
        if canal is not None and getattr(sys, "frozen", False):  # só o executável publicado se atualiza
            atualizacao.limpar_versao_anterior()
            QtCore.QTimer.singleShot(3000, self.verificar)
            self._timer = QtCore.QTimer(self, interval=6 * 60 * 60 * 1000, timeout=self.verificar)
            self._timer.start()

    def verificar(self):
        if self._ocupada or self._canal is None:
            return
        import threading

        def trabalho():
            try:
                self.sinais.pronta.emit(atualizacao.verificar(self._canal, self._versao))
            except Exception:
                pass  # sem internet, GitHub fora etc.: tenta de novo na próxima vez

        threading.Thread(target=trabalho, daemon=True).start()

    def _mostrar(self, nova):
        if not nova or nova.numero == self._dispensada:
            return
        self._nova = nova
        self.mensagem.setText(f"Nova versão {nova.numero} do {self._programa} disponível (você usa a {self._versao}).")
        self.bt_novidades.setVisible(bool(nova.novidades_url))
        self.show()

    def _depois(self):
        self._dispensada = self._nova.numero if self._nova else None
        self.hide()

    def _novidades(self):
        if self._nova and self._nova.novidades_url:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(self._nova.novidades_url))

    def _atualizar(self):
        if self._ocupada:
            self._cancelar = True
            return
        import threading

        self._ocupada, self._cancelar = True, False
        self.mensagem.setText(f"Baixando a versão {self._nova.numero}…")
        self.bt_atualizar.setText("Cancelar")
        self.bt_depois.hide()
        self.barra.setValue(0)
        self.barra.show()

        def trabalho():
            try:
                arq = atualizacao.baixar(self._nova, self._canal.executavel, self.sinais.progresso.emit, lambda: self._cancelar)
                self.sinais.baixado.emit(arq)
            except atualizacao.ErroAtualizacao as erro:
                self.sinais.falhou.emit(str(erro))
            except Exception:
                self.sinais.falhou.emit("Não foi possível baixar a atualização. Verifique a internet e tente de novo.")

        threading.Thread(target=trabalho, daemon=True).start()

    def _aplicar(self, arquivo):
        self.mensagem.setText("Instalando a versão nova. O programa vai fechar e abrir de novo.")
        try:
            fechar = atualizacao.aplicar(arquivo)
        except Exception:
            self._erro("Não foi possível iniciar a atualização. Tente de novo mais tarde.")
            return
        if fechar:
            QtWidgets.QApplication.quit()
        else:
            self._erro("A atualização precisa da permissão de administrador.")

    def _erro(self, texto: str):
        self._ocupada = False
        self.barra.hide()
        self.bt_depois.show()
        self.bt_atualizar.setText("Tentar de novo")
        self.mensagem.setText(texto)


# ------------------------------------------------------------------ rodapé e menu
class Rodape(QtWidgets.QFrame):
    def __init__(self, marca: Marca, versao: str, parent=None):
        super().__init__(parent)
        self.setObjectName("rodape")
        self.setFixedHeight(marca.comum["rodape"]["altura"])
        tam = marca.comum["texto"]["secundario"][0]
        self.setStyleSheet(f"#rodape {{ background: {marca.cores['cabecalho']}; }}"
                           f"#rodape QLabel {{ color: #CBD5E1; background: transparent; font-size: {tam}px; }}")
        lay = QtWidgets.QHBoxLayout(self)
        m = marca.comum["conteudo"]["margem"]
        lay.setContentsMargins(m[3], 0, m[1], 0)
        self.status = QtWidgets.QLabel("Pronto")
        self.conta = QtWidgets.QLabel("")
        self.versao = QtWidgets.QLabel(f"v{versao}")
        lay.addWidget(self.status, 1)
        lay.addWidget(self.conta)
        lay.addSpacing(16)
        lay.addWidget(self.versao)


class MenuLateral(QtWidgets.QFrame):
    """Menu de seções (só para programas com duas ou mais). Emite o índice escolhido."""

    escolhido = Signal(int)

    def __init__(self, marca: Marca, parent=None):
        super().__init__(parent)
        k, c = marca.comum["menu-lateral"], marca.cores
        self.setObjectName("menuLateral")
        self.setFixedWidth(k["largura"])
        self.setStyleSheet(
            f"#menuLateral {{ background: {c['superficie']}; border-right: 1px solid {c['borda']}; }}"
            f"#menuLateral QPushButton {{ text-align: left; min-height: {k['item-altura']}px; max-height: {k['item-altura']}px;"
            f" border: 0; border-radius: {marca.raio_controle}px; padding: 0 12px; background: transparent; color: {c['texto-suave']}; }}"
            f"#menuLateral QPushButton:hover {{ background: {c['fundo']}; color: {c['texto']}; }}"
            f"#menuLateral QPushButton:checked {{ background: {rgba(c['acao'], 0.12)}; color: {c['acao']}; }}")
        self._lay = QtWidgets.QVBoxLayout(self)
        self._lay.setContentsMargins(12, 16, 12, 16)
        self._lay.setSpacing(4)
        self._lay.addStretch(1)
        self._grupo = QtWidgets.QButtonGroup(self)
        self._grupo.setExclusive(True)
        self._grupo.idClicked.connect(self.escolhido.emit)
        self._icone = k["icone"]

    def adicionar(self, texto: str, icone: QtGui.QIcon | None = None) -> int:
        b = QtWidgets.QPushButton(texto)
        b.setCheckable(True)
        if icone:
            b.setIcon(icone)
            b.setIconSize(QtCore.QSize(self._icone, self._icone))
        indice = len(self._grupo.buttons())
        self._grupo.addButton(b, indice)
        self._lay.insertWidget(indice, b)
        if indice == 0:
            b.setChecked(True)
        return indice



# ------------------------------------------------------------------ licença (só Nexotool)
class _SinaisLicenca(QtCore.QObject):
    situacao = Signal(object)
    pedido = Signal(object)
    falhou = Signal(str)


class PainelLicenca(QtWidgets.QWidget):
    """Cobre o menu e as páginas enquanto a licença não está liberada (só na versão Nexotool).
    Mesmo fluxo e textos dos painéis C#: retoma o acesso salvo → senão "Entrar pelo navegador" → sessão aberta."""

    def __init__(self, janela: "JanelaPadrao", produto: str):
        super().__init__()
        self._janela, self._programa = janela, janela.programa
        self.guarda = licenca.criar(produto, janela.programa, janela.versao)
        self._sinais = _SinaisLicenca()
        self._pedido: licenca.PedidoLogin | None = None
        self._espera: threading.Event | None = None
        self._acao_principal = self._acao_secundaria = None
        m, k = janela.marca, janela.marca.comum

        fora = QtWidgets.QVBoxLayout(self)
        fora.addStretch(1)
        linha = QtWidgets.QHBoxLayout()
        linha.addStretch(1)
        cartao = Cartao(m)
        cartao.setFixedWidth(k["dialogo"]["largura"] + 80)
        pad = k["dialogo"]["padding"]
        cartao.layout_.setContentsMargins(pad, pad, pad, pad)
        cartao.layout_.setSpacing(0)
        linha.addWidget(cartao)
        linha.addStretch(1)
        fora.addLayout(linha)
        fora.addStretch(1)

        self._titulo = QtWidgets.QLabel(objectName="tituloDialogo", wordWrap=True)
        self._texto = QtWidgets.QLabel(wordWrap=True)
        self._codigo = QtWidgets.QLabel(alignment=QtCore.Qt.AlignCenter, objectName="codigoLicenca")
        self._codigo.setStyleSheet(
            f"#codigoLicenca {{ background: {rgba(m.cores['acao'], 0.12)}; border-radius: {m.raio_controle}px;"
            f" padding: 12px 16px; font-family: \"{m.fonte_mono}\"; font-size: 26px; font-weight: 600; color: {m.cores['texto']}; }}")
        self._situacao = QtWidgets.QLabel(objectName="secundario", wordWrap=True)
        self._principal = QtWidgets.QPushButton(objectName="primario")
        self._secundario = QtWidgets.QPushButton()
        self._link = QtWidgets.QPushButton("Obter licença no site", objectName="link")
        botoes = QtWidgets.QHBoxLayout()
        botoes.setSpacing(k["controles"]["entre-botoes"])
        botoes.addWidget(self._link)
        botoes.addStretch(1)
        botoes.addWidget(self._secundario)
        botoes.addWidget(self._principal)
        cl = cartao.layout_
        cl.addWidget(self._titulo)
        cl.addSpacing(8)
        cl.addWidget(self._texto)
        self._esp_codigo = QtWidgets.QSpacerItem(0, 16)
        cl.addItem(self._esp_codigo)
        cl.addWidget(self._codigo)
        self._esp_situacao = QtWidgets.QSpacerItem(0, 12)
        cl.addItem(self._esp_situacao)
        cl.addWidget(self._situacao)
        cl.addSpacing(20)
        cl.addLayout(botoes)

        self._principal.clicked.connect(lambda: self._acao_principal and self._acao_principal())
        self._secundario.clicked.connect(lambda: self._acao_secundaria and self._acao_secundaria())
        self._link.clicked.connect(lambda: licenca.abrir_no_navegador(licenca.SITE_CONTA))
        self._sinais.situacao.connect(self._mostrar)
        self._sinais.pedido.connect(self._aguardar)
        self._sinais.falhou.connect(self._falha_ao_comecar)
        self.guarda.ao_mudar = self._sinais.situacao.emit
        self._conectando("Conferindo a licença…")
        QtCore.QTimer.singleShot(0, lambda: self._em_fundo(self.guarda.retomar))

    def _em_fundo(self, trabalho):
        threading.Thread(target=trabalho, daemon=True).start()

    def fechar(self):
        """Ao fechar a janela: encerra a sessão no servidor (espera no máximo 4 s)."""
        if self._espera:
            self._espera.set()
        t = threading.Thread(target=self.guarda.fechar, daemon=True)
        t.start()
        t.join(4)

    def _estado(self, titulo, texto, principal=None, acao_principal=None, secundario=None, acao_secundaria=None):
        self._titulo.setText(titulo)
        self._texto.setText(texto)
        self._principal.setText(principal or "")
        self._principal.setVisible(principal is not None)
        self._acao_principal = acao_principal
        self._secundario.setText(secundario or "")
        self._secundario.setVisible(secundario is not None)
        self._acao_secundaria = acao_secundaria
        self._mostrar_codigo(False)
        self._aviso("")

    def _mostrar_codigo(self, sim: bool):
        self._codigo.setVisible(sim)
        self._esp_codigo.changeSize(0, 16 if sim else 0)
        self._codigo.parentWidget().layout().invalidate()

    def _aviso(self, texto: str):
        """Linha de situação; vazia, some junto com o espaço de 12 antes dela."""
        self._situacao.setText(texto)
        self._situacao.setVisible(bool(texto))
        self._esp_situacao.changeSize(0, 12 if texto else 0)
        self._situacao.parentWidget().layout().invalidate()

    def _conectando(self, texto: str):
        self._estado(f"{self._programa} · conta Nexotool", texto)
        self._janela._mostrar_licenca(True)

    def _mostrar(self, st: licenca.Situacao):
        conta = self._janela.rodape.conta
        g = self.guarda
        if st.estado == licenca.AUTORIZADO:
            conta.setText("Licença ativa")
            self._janela._mostrar_licenca(False)
            return
        if st.estado == licenca.SEM_COMUNICACAO and g.autorizada:
            conta.setText(f"Sem comunicação · liberado por {int(-(-g.liberada_por // 60))} min")
            self._janela._mostrar_licenca(False)
            return
        if st.estado == licenca.SEM_COMUNICACAO:
            conta.setText("Sem comunicação")
            self._estado("Sem comunicação com o servidor", st.mensagem, "Tentar de novo", self._retomar)
        elif st.estado == licenca.CONFLITO:
            conta.setText("Conta em uso em outro computador")
            self._estado("Conta em uso", st.mensagem, "Tentar de novo", self._retomar, "Sair da conta", self._sair)
        elif st.estado == licenca.NEGADO:
            conta.setText("Sem licença")
            self._estado("Licença não liberada", st.mensagem + " A licença é liberada pelo site Nexotool, com cupom.",
                         "Tentar de novo", self._retomar, "Sair da conta", self._sair)
        else:
            if self._pedido is not None and self._espera is not None:
                return  # aguardando a confirmação no site
            conta.setText("Sem conta conectada")
            self._estado("Entre com sua conta Nexotool",
                         f"O {self._programa} precisa de uma licença ativa na sua conta do site Nexotool. "
                         "O site abre no navegador e você confirma um código.",
                         "Entrar pelo navegador", self._entrar)
            if st.codigo:
                self._aviso(st.mensagem)
        self._janela._mostrar_licenca(True)

    def _retomar(self):
        self._conectando("Conectando…")
        self._em_fundo(self.guarda.retomar)

    def _sair(self):
        self._conectando("Saindo da conta…")
        self._em_fundo(self.guarda.sair)

    def _entrar(self):
        self._conectando("Pedindo o código ao servidor…")

        def trabalho():
            try:
                self._sinais.pedido.emit(self.guarda.iniciar_login())
            except licenca.ErroNpap as e:
                self._sinais.falhou.emit("Sem comunicação com o servidor. Verifique a internet." if e.rede else e.mensagem)

        self._em_fundo(trabalho)

    def _falha_ao_comecar(self, texto: str):
        self._estado("Não foi possível começar", texto, "Tentar de novo", self._entrar)

    def _copiar(self, codigo: str):
        QtWidgets.QApplication.clipboard().setText(codigo)
        self._aviso("Código copiado.")

    def _aguardar(self, pedido: licenca.PedidoLogin):
        self._pedido = pedido
        self._estado("Confirme no navegador",
                     "O site da Nexotool abriu no navegador. Entre na sua conta, confira se o código abaixo "
                     "é o mesmo e clique em Autorizar.",
                     "Abrir o site de novo", lambda: licenca.abrir_no_navegador(pedido.verification_uri_complete),
                     "Copiar código", lambda: self._copiar(pedido.user_code))
        self._codigo.setText(pedido.user_code)
        self._mostrar_codigo(True)
        self._aviso("Aguardando a confirmação no site…")
        licenca.abrir_no_navegador(pedido.verification_uri_complete)
        espera = self._espera = threading.Event()

        def trabalho():
            st = self.guarda.concluir_login(pedido, espera)
            self._pedido = None
            self._espera = None
            if st is not None:
                self._sinais.situacao.emit(st)

        self._em_fundo(trabalho)


# ------------------------------------------------------------------ janela
class JanelaPadrao(QtWidgets.QWidget):
    """Janela principal do padrão. Use `conteudo` (QVBoxLayout) ou `adicionar_secao()`."""

    def __init__(self, marca: Marca, programa: str, versao: str, canal: atualizacao.Canal | None = None,
                 icone: str | Path | None = None, parent=None):
        """`icone`: .ico do próprio programa na marca (ex.: icones/datarestore.ico); sem ele, o ícone da marca."""
        super().__init__(parent)
        self.marca = marca
        self.programa, self.versao = programa, versao
        k = marca.comum
        self.setWindowFlags(QtCore.Qt.Window | QtCore.Qt.FramelessWindowHint
                            | QtCore.Qt.WindowMinMaxButtonsHint | QtCore.Qt.WindowSystemMenuHint)
        self.setWindowTitle(programa)
        arquivo_icone = Path(icone) if icone else marca.icone
        if arquivo_icone.is_file():
            self.setWindowIcon(QtGui.QIcon(str(arquivo_icone)))
        self.setObjectName("fundo")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)

        raiz = QtWidgets.QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        self.cabecalho = Cabecalho(self, marca, programa)
        raiz.addWidget(self.cabecalho)
        raiz.addWidget(LinhaDegrade(marca, k["linha-de-destaque"]["altura"]))
        self.faixa_atualizacao = FaixaAtualizacao(marca, programa, versao, canal)
        raiz.addWidget(self.faixa_atualizacao)

        meio = QtWidgets.QHBoxLayout()
        meio.setContentsMargins(0, 0, 0, 0)
        meio.setSpacing(0)
        self.menu = MenuLateral(marca)
        self.menu.hide()
        meio.addWidget(self.menu)
        self.paginas = QtWidgets.QStackedWidget()
        meio.addWidget(self.paginas, 1)
        # área do meio: menu + páginas, ou o painel de licença no lugar dos dois
        self._area = QtWidgets.QStackedWidget()
        trabalho = QtWidgets.QWidget()
        trabalho.setLayout(meio)
        self._area.addWidget(trabalho)
        raiz.addWidget(self._area, 1)
        self._licenca: PainelLicenca | None = None
        self.menu.escolhido.connect(self.paginas.setCurrentIndex)

        self.conteudo = self._nova_pagina()
        self.rodape = Rodape(marca, versao)
        raiz.addWidget(self.rodape)

        larg, alt = k["janela"]["inicial"]
        self.setMinimumSize(*k["janela"]["minima"])
        tela = QtWidgets.QApplication.primaryScreen()
        if tela is not None:
            g, lim = tela.availableGeometry(), k["janela"]["limite-tela"]
            larg, alt = min(larg, int(g.width() * lim)), min(alt, int(g.height() * lim))
            self.resize(larg, alt)
            self.move(g.center() - self.rect().center())
        else:
            self.resize(larg, alt)

        E = QtCore.Qt
        self._alcas = [_Alca(self, b) for b in (
            E.LeftEdge, E.RightEdge, E.TopEdge, E.BottomEdge, E.LeftEdge | E.TopEdge,
            E.RightEdge | E.TopEdge, E.LeftEdge | E.BottomEdge, E.RightEdge | E.BottomEdge)]
        self._moldura_ok = False

    def _nova_pagina(self) -> QtWidgets.QVBoxLayout:
        k = self.marca.comum["conteudo"]
        rolagem = QtWidgets.QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QtWidgets.QFrame.NoFrame)
        rolagem.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        miolo = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(miolo)
        m = k["margem"]
        lay.setContentsMargins(m[3], m[0], m[1], m[2])
        lay.setSpacing(k["entre-cartoes"])
        rolagem.setWidget(miolo)
        self.paginas.addWidget(rolagem)
        return lay

    def adicionar_secao(self, texto: str, icone: QtGui.QIcon | None = None) -> QtWidgets.QVBoxLayout:
        """Cria mais uma seção no menu lateral (o menu aparece a partir da segunda)."""
        if self.menu._grupo.buttons():
            lay = self._nova_pagina()
        else:
            lay = self.conteudo
        self.menu.adicionar(texto, icone)
        self.menu.setVisible(len(self.menu._grupo.buttons()) >= 2)
        return lay

    def exigir_licenca(self, produto: str) -> None:
        """Só na versão Nexotool: cobre o menu e as páginas até a licença do site ficar ativa (login pelo
        navegador, licença liberada por cupom). Na Datarestore não faz nada. Chame antes de mostrar a janela."""
        if self.marca.id != "nexotool" or self._licenca is not None:
            return
        self._licenca = PainelLicenca(self, produto)
        self._area.addWidget(self._licenca)
        self._area.setCurrentWidget(self._licenca)

    @property
    def licenca_liberada(self) -> bool:
        """Licença liberada agora (sempre True na Datarestore). Confira antes de operações protegidas."""
        return self._licenca is None or self._licenca.guarda.autorizada

    @property
    def guarda_licenca(self) -> licenca.GuardaLicenca | None:
        return self._licenca.guarda if self._licenca else None

    def _mostrar_licenca(self, sim: bool) -> None:
        if self._licenca is not None:
            self._area.setCurrentIndex(1 if sim else 0)

    def closeEvent(self, e):
        if self._licenca is not None:
            self._licenca.fechar()
        super().closeEvent(e)

    def titulo_pagina(self, texto: str, subtitulo: str = "", layout: QtWidgets.QVBoxLayout | None = None):
        lay = layout or self.conteudo
        lay.addWidget(QtWidgets.QLabel(texto, objectName="tituloPagina"))
        if subtitulo:
            lay.addWidget(QtWidgets.QLabel(subtitulo, objectName="subtitulo", wordWrap=True))

    # moldura do Windows 11 (cantos arredondados e sombra)
    def showEvent(self, e):
        super().showEvent(e)
        if not self._moldura_ok:
            self._moldura_ok = True
            ajustar_moldura_windows(int(self.winId()))

    def changeEvent(self, e):
        if e.type() == QtCore.QEvent.WindowStateChange:
            self.cabecalho.atualizar_botao()
            self._posicionar_alcas()
        super().changeEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._posicionar_alcas()

    def _posicionar_alcas(self):
        m, w, h, E = self.marca.comum["janela"]["faixa-redimensionar"], self.width(), self.height(), QtCore.Qt
        livre = not (self.isMaximized() or self.isFullScreen())
        for a in self._alcas:
            b = a.bordas
            x = 0 if b & E.LeftEdge else (w - m if b & E.RightEdge else m)
            y = 0 if b & E.TopEdge else (h - m if b & E.BottomEdge else m)
            a.setGeometry(x, y, m if b & (E.LeftEdge | E.RightEdge) else w - 2 * m,
                          m if b & (E.TopEdge | E.BottomEdge) else h - 2 * m)
            a.setVisible(livre)
            a.raise_()


class _Alca(QtWidgets.QWidget):
    def __init__(self, janela, bordas):
        super().__init__(janela)
        self.bordas = bordas
        E = QtCore.Qt
        if bordas in (E.LeftEdge | E.TopEdge, E.RightEdge | E.BottomEdge):
            self.setCursor(E.SizeFDiagCursor)
        elif bordas in (E.RightEdge | E.TopEdge, E.LeftEdge | E.BottomEdge):
            self.setCursor(E.SizeBDiagCursor)
        elif bordas in (E.LeftEdge, E.RightEdge):
            self.setCursor(E.SizeHorCursor)
        else:
            self.setCursor(E.SizeVerCursor)

    def mousePressEvent(self, e):
        alca = self.window().windowHandle()
        if e.button() == QtCore.Qt.LeftButton and alca is not None and alca.startSystemResize(self.bordas):
            e.accept()
            return
        super().mousePressEvent(e)


def ajustar_moldura_windows(hwnd: int) -> None:
    """No Windows 11 devolve à janela sem borda os cantos arredondados e a sombra do sistema."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        dwm = ctypes.windll.dwmapi
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), ctypes.sizeof(pref))

        class MARGINS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]

        dwm.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(MARGINS(0, 0, 1, 0)))
    except Exception:
        pass
