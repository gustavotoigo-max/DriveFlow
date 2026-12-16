"""Licença dos programas Nexotool (sem Qt): conta do site, login pelo navegador e sessão única no servidor NPAPcore.

Só a versão Nexotool pede licença (decisão de 16/12/2026); a Datarestore abre livre — veja `exigida()`.
É a mesma lógica das bibliotecas C# (MarcaUi.WinForms/Nucleo/Licenca), com os mesmos textos e regras:

- sem servidor na abertura = sem acesso (não há modo offline);
- acesso renovado a cada `refresh_in` (5 min); vale `expires_in` (10 min) e nunca é prolongado localmente;
- sem comunicação: o programa continua liberado só até o acesso vencer; depois bloqueia e segue tentando reconectar.

Endereço do servidor, nesta ordem: variável NEXOTOOL_SERVIDOR, arquivo %LOCALAPPDATA%\\<programa>\\servidor.txt
ou `SERVIDOR_PADRAO`. A licença sai pelo site (cupom cadastrado no ADM).
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .marca import marca_atual

#: Enquanto não há VPS, o servidor roda na VM publicada pelo Tailscale Funnel (o mesmo do FbRecovery).
SERVIDOR_PADRAO = "https://npapcore.tailb8963f.ts.net/"
#: Página da conta no site, para "Obter licença no site".
SITE_CONTA = "https://win-portal.vercel.app/pt/conta"
TEMPO_LIMITE = 20


def exigida() -> bool:
    """A licença só é exigida na marca Nexotool."""
    return marca_atual() == "nexotool"


def _pasta_usuario(programa: str) -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / programa


def interpretar(texto: str | None) -> str | None:
    """Aceita "192.168.0.50:5080", "http://..." ou "https://...". Sempre termina com "/"."""
    t = (texto or "").strip()
    if not t:
        return None
    if "://" not in t:
        t = "http://" + t
    if not t.endswith("/"):
        t += "/"
    u = urlparse(t)
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    return t


def servidor(programa: str) -> str:
    u = interpretar(os.environ.get("NEXOTOOL_SERVIDOR"))
    if u:
        return u
    try:
        arq = _pasta_usuario(programa) / "servidor.txt"
        if arq.is_file():
            u = interpretar(arq.read_text(encoding="utf-8"))
            if u:
                return u
    except OSError:
        pass
    return SERVIDOR_PADRAO


def abrir_no_navegador(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:
        pass


# ------------------------------------------------------------------ cliente HTTP
class ErroNpap(Exception):
    """Erro devolvido pelo servidor NPAPcore (ou falha de rede, com codigo "NETWORK")."""

    def __init__(self, status: int, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.status, self.codigo, self.mensagem = status, codigo, mensagem

    @property
    def rede(self) -> bool:
        return self.codigo == "NETWORK"


@dataclass(frozen=True)
class PedidoLogin:
    device_code: str
    user_code: str
    verification_uri: str
    verification_uri_complete: str
    expires_in: int
    interval: int


@dataclass(frozen=True)
class Tokens:
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_in: int


@dataclass(frozen=True)
class Sessao:
    session_id: str
    generation: int
    heartbeat_interval: int


@dataclass(frozen=True)
class Conflito:
    device_label: str | None
    since: str | None


class ClienteNpap:
    """Chamadas HTTP ao servidor NPAPcore (API v1). Sem estado: quem guarda tokens é a `GuardaLicenca`."""

    def __init__(self, base: str, produto: str, versao: str):
        self.base, self.produto, self.versao = base, produto, versao
        self.ultimo_conflito: Conflito | None = None

    def pedir_codigo(self, aparelho: str, rotulo: str | None) -> PedidoLogin:
        r = self._enviar("api/v1/auth/device", {"product_id": self.produto, "device_id": aparelho,
                                                "device_label": rotulo, "client_version": self.versao})
        return PedidoLogin(r["device_code"], r["user_code"], r["verification_uri"],
                           r.get("verification_uri_complete") or r["verification_uri"],
                           int(r["expires_in"]), int(r.get("interval", 5)))

    def consultar_token(self, device_code: str, aparelho: str) -> Tokens:
        return self._tokens(self._enviar("api/v1/auth/token", {"device_code": device_code, "device_id": aparelho}))

    def renovar(self, refresh: str, aparelho: str) -> Tokens:
        return self._tokens(self._enviar("api/v1/auth/refresh", {"refresh_token": refresh, "device_id": aparelho}))

    def sair(self, acesso: str, tempo: float = 5) -> None:
        self._enviar("api/v1/auth/logout", None, acesso, tempo)

    def abrir_sessao(self, acesso: str) -> Sessao:
        r = self._enviar("api/v1/sessions", None, acesso)
        return Sessao(str(r["session_id"]), int(r["generation"]), int(r.get("heartbeat_interval", 60)))

    def sinal_de_vida(self, acesso: str, s: Sessao) -> None:
        self._enviar(f"api/v1/sessions/{s.session_id}/heartbeat", {"generation": s.generation}, acesso)

    def fechar_sessao(self, acesso: str, s: Sessao, tempo: float = 3) -> None:
        self._enviar(f"api/v1/sessions/{s.session_id}/close", {"generation": s.generation}, acesso, tempo)

    @staticmethod
    def _tokens(r: dict) -> Tokens:
        return Tokens(r["access_token"], int(r["expires_in"]), r["refresh_token"], int(r.get("refresh_in", 300)))

    def _enviar(self, caminho: str, corpo: dict | None, acesso: str | None = None, tempo: float = TEMPO_LIMITE):
        dados = None if corpo is None else json.dumps({k: v for k, v in corpo.items() if v is not None}).encode()
        req = urllib.request.Request(self.base + caminho, data=dados if dados is not None else b"", method="POST")
        req.add_header("User-Agent", f"{self.produto}/{self.versao}")
        req.add_header("Accept", "application/json")
        if dados is not None:
            req.add_header("Content-Type", "application/json")
        if acesso:
            req.add_header("Authorization", "Bearer " + acesso)
        try:
            with urllib.request.urlopen(req, timeout=tempo) as resp:
                texto = resp.read().decode("utf-8", "replace")
                return json.loads(texto) if texto.strip() else None
        except urllib.error.HTTPError as e:
            texto = e.read().decode("utf-8", "replace")
            codigo, mensagem = f"HTTP_{e.code}", f"Erro {e.code} do servidor."
            try:
                d = json.loads(texto)
                codigo = d.get("code") or codigo
                mensagem = d.get("message") or mensagem
                if codigo == "SESSION_ALREADY_ACTIVE":
                    self.ultimo_conflito = Conflito(d.get("device_label"), d.get("since"))
            except (ValueError, AttributeError):
                pass  # corpo não-JSON (proxy, página de erro): fica o código HTTP
            if e.code >= 500:  # servidor fora do ar ou com erro interno: temporário
                codigo = "NETWORK"
            raise ErroNpap(e.code, codigo, mensagem) from None
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            motivo = getattr(e, "reason", e)
            raise ErroNpap(0, "NETWORK", f"Sem comunicação com o servidor: {motivo}") from None


# ------------------------------------------------------------------ computador e acesso salvo
def identidade_aparelho(produto: str, programa: str) -> tuple[str, str]:
    """(id, rótulo). O servidor guarda só o SHA-256. Base: MachineGuid do Windows, combinado com o produto."""
    bruto = _machine_guid() or _id_substituto(programa)
    ident = hashlib.sha256(f"npap|{produto}|{bruto}".encode()).hexdigest()
    return ident, socket.gethostname()


def _machine_guid() -> str | None:
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return winreg.QueryValueEx(k, "MachineGuid")[0]
        for f in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            if os.path.isfile(f):
                return Path(f).read_text().strip()
    except OSError:
        pass
    return None


def _id_substituto(programa: str) -> str:
    arq = _pasta_usuario(programa) / "aparelho.id"
    try:
        if arq.is_file():
            return arq.read_text().strip()
        arq.parent.mkdir(parents=True, exist_ok=True)
        novo = uuid.uuid4().hex
        arq.write_text(novo)
        return novo
    except OSError:
        return socket.gethostname()


class ArmazemToken:
    """Refresh token em %LOCALAPPDATA%\\<programa>\\sessao.dat, cifrado com DPAPI (só o mesmo usuário do Windows lê).
    Fora do Windows fica só na memória."""

    def __init__(self, programa: str, arquivo: Path | None = None):
        self._arquivo = arquivo or (_pasta_usuario(programa) / "sessao.dat")
        self._entropia = f"{programa}|NPAPcore|refresh-token|v1".encode()
        self._memoria: str | None = None

    def carregar(self) -> str | None:
        if sys.platform != "win32":
            return self._memoria
        try:
            if not self._arquivo.is_file():
                return None
            return _dpapi(self._arquivo.read_bytes(), self._entropia, proteger=False).decode()
        except Exception:
            self.limpar()  # corrompido ou de outro usuário: pede login de novo
            return None

    def salvar(self, refresh: str) -> None:
        if sys.platform != "win32":
            self._memoria = refresh
            return
        self._arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._arquivo.with_suffix(".tmp")
        tmp.write_bytes(_dpapi(refresh.encode(), self._entropia, proteger=True))
        os.replace(tmp, self._arquivo)

    def limpar(self) -> None:
        self._memoria = None
        try:
            self._arquivo.unlink(missing_ok=True)
        except OSError:
            pass


def _dpapi(dados: bytes, entropia: bytes, proteger: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b: bytes):
        buf = ctypes.create_string_buffer(b, len(b))
        return BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    entrada, _b1 = blob(dados)
    ent, _b2 = blob(entropia)
    saida = BLOB()
    crypt = ctypes.windll.crypt32
    f = crypt.CryptProtectData if proteger else crypt.CryptUnprotectData
    # CRYPTPROTECT_UI_FORBIDDEN; escopo do usuário atual
    if not f(ctypes.byref(entrada), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(saida)):
        raise OSError("DPAPI falhou")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(saida.pbData)


# ------------------------------------------------------------------ guarda
ENTRAR, AUTORIZADO, SEM_COMUNICACAO, CONFLITO, NEGADO = "entrar", "autorizado", "sem_comunicacao", "conflito", "negado"


@dataclass(frozen=True)
class Situacao:
    estado: str
    mensagem: str
    codigo: str | None = None


class GuardaLicenca:
    """Mantém o programa autorizado: login pelo navegador, sessão única, sinal de vida e renovação do acesso.
    `ao_mudar(situacao)` é chamado de outra thread (a interface precisa repassar para a thread da tela)."""

    MARGEM = 15
    REPETIR = 5

    def __init__(self, cliente: ClienteNpap, armazem: ArmazemToken, aparelho: tuple[str, str], programa: str,
                 relogio: Callable[[], float] = time.monotonic):
        self._api, self._armazem, self._programa, self._agora = cliente, armazem, programa, relogio
        self._aparelho, self._rotulo = aparelho
        self._trava = threading.RLock()
        self._acesso: str | None = None
        self._vence = 0.0
        self._renovar_em = 0.0
        self._sessao: Sessao | None = None
        self._parar: threading.Event | None = None
        self._ciclo: threading.Thread | None = None
        self.situacao = Situacao(ENTRAR, "Entre com sua conta.")
        self.ao_mudar: Callable[[Situacao], None] | None = None

    @property
    def autorizada(self) -> bool:
        return (self.situacao.estado in (AUTORIZADO, SEM_COMUNICACAO) and self._sessao is not None
                and self._agora() < self._vence)

    @property
    def liberada_por(self) -> float:
        """Segundos de autorização que ainda restam (só faz sentido sem comunicação)."""
        return max(0.0, self._vence - self._agora()) if self._sessao else 0.0

    # entrada
    def retomar(self) -> Situacao:
        """Tenta entrar sozinho com o acesso salvo da última vez. Também serve para "Tentar de novo"."""
        self._parar_ciclo()
        with self._trava:
            refresh = self._armazem.carregar()
            if refresh is None:
                return self._definir(ENTRAR, "Entre com sua conta pelo navegador.")
            try:
                self._aceitar(self._api.renovar(refresh, self._aparelho))
            except ErroNpap as e:
                if e.rede:
                    return self._definir(SEM_COMUNICACAO,
                                         "Sem comunicação com o servidor. Verifique a internet e tente de novo.", e.codigo)
                return self._falha(e)
            return self._abrir_e_iniciar()

    def iniciar_login(self) -> PedidoLogin:
        """Passo 1 do login: pede o código que a pessoa confirma no site."""
        return self._api.pedir_codigo(self._aparelho, self._rotulo)

    def concluir_login(self, pedido: PedidoLogin, cancelar: threading.Event | None = None) -> Situacao | None:
        """Passo 2: aguarda a confirmação no site e abre a sessão. None se cancelado."""
        self._parar_ciclo()
        cancelar = cancelar or threading.Event()
        intervalo = max(1, pedido.interval)
        limite = self._agora() + pedido.expires_in
        while self._agora() < limite:
            if cancelar.wait(intervalo):
                return None
            try:
                tokens = self._api.consultar_token(pedido.device_code, self._aparelho)
            except ErroNpap as e:
                if e.codigo in ("AUTHORIZATION_PENDING", "NETWORK"):
                    continue
                if e.codigo == "SLOW_DOWN":
                    intervalo += 5
                    continue
                if e.codigo in ("EXPIRED_TOKEN", "INVALID_DEVICE_CODE"):
                    return self._definir(ENTRAR, "O código expirou. Clique em Entrar pelo navegador de novo.", e.codigo)
                if e.codigo == "ACCESS_DENIED":
                    return self._definir(ENTRAR, "O login foi recusado no site.", e.codigo)
                return self._falha(e)
            with self._trava:
                self._aceitar(tokens)
                return self._abrir_e_iniciar()
        return self._definir(ENTRAR, "O código expirou. Clique em Entrar pelo navegador de novo.", "EXPIRED_TOKEN")

    # saída
    def sair(self) -> None:
        """Sair da conta neste computador: revoga o acesso no servidor e apaga o acesso salvo."""
        self._parar_ciclo()
        with self._trava:
            if self._acesso:
                try:
                    self._api.sair(self._acesso)
                except ErroNpap:
                    pass  # sem rede: o acesso vence sozinho
            self._armazem.limpar()
            self._esquecer()
            self._definir(ENTRAR, "Você saiu da conta.")

    def fechar(self) -> None:
        """Ao fechar o programa: encerra a sessão (libera a conta) e mantém o acesso salvo."""
        self._parar_ciclo()
        with self._trava:
            if self._acesso and self._sessao:
                try:
                    self._api.fechar_sessao(self._acesso, self._sessao)
                except ErroNpap:
                    pass
            self._sessao = None

    # ciclo
    def _aceitar(self, t: Tokens) -> None:
        self._acesso = t.access_token
        self._armazem.salvar(t.refresh_token)
        agora = self._agora()
        self._vence = agora + t.expires_in - self.MARGEM
        self._renovar_em = agora + max(5, t.refresh_in)

    def _esquecer(self) -> None:
        self._acesso, self._sessao, self._vence, self._renovar_em = None, None, 0.0, 0.0

    def _abrir_e_iniciar(self) -> Situacao:
        st = self._tentar_abrir()
        if st.estado in (AUTORIZADO, SEM_COMUNICACAO):
            self._iniciar_ciclo()
        return st

    def _tentar_abrir(self) -> Situacao:
        try:
            self._sessao = self._api.abrir_sessao(self._acesso or "")
            return self._definir(AUTORIZADO, "Conectado. Licença ativa.")
        except ErroNpap as e:
            self._sessao = None
            if e.codigo == "SESSION_ALREADY_ACTIVE":
                c = self._api.ultimo_conflito
                onde = f" no computador {c.device_label}" if c and c.device_label else ""
                desde = ""
                if c and c.since:
                    try:
                        desde = " desde " + datetime.fromisoformat(c.since.replace("Z", "+00:00")).astimezone().strftime("%d/%m %H:%M")
                    except ValueError:
                        pass
                return self._definir(CONFLITO, f"Sua conta já está em uso{onde}{desde}. Feche o programa lá "
                                               "(ou aguarde até 30 min se ele travou) e tente de novo.", e.codigo)
            if e.rede:
                return self._definir(SEM_COMUNICACAO, "Sem comunicação com o servidor. Tentando reconectar…", e.codigo)
            return self._falha(e)

    def _iniciar_ciclo(self) -> None:
        parar = threading.Event()
        self._parar = parar

        def girar():
            while True:
                espera = (max(1, self._sessao.heartbeat_interval)
                          if self._sessao and self.situacao.estado == AUTORIZADO else self.REPETIR)
                if parar.wait(espera):
                    return
                with self._trava:
                    if parar.is_set():
                        return
                    try:
                        if not self._volta():
                            return
                    except Exception as e:  # noqa: BLE001 - falha inesperada não derruba o programa
                        self._definir(SEM_COMUNICACAO, f"Falha inesperada: {e}", "CLIENT_ERROR")

        self._ciclo = threading.Thread(target=girar, daemon=True, name="licenca")
        self._ciclo.start()

    def _parar_ciclo(self) -> None:
        parar, ciclo = self._parar, self._ciclo
        self._parar = self._ciclo = None
        if parar:
            parar.set()
        if ciclo and ciclo is not threading.current_thread():
            ciclo.join(timeout=25)

    def _volta(self) -> bool:
        """Uma volta do ciclo. False quando chegou a um estado que exige ação da pessoa."""
        agora = self._agora()
        if agora >= self._renovar_em or agora >= self._vence:
            refresh = self._armazem.carregar()
            if refresh is None:
                self._esquecer()
                self._definir(ENTRAR, "Entre com sua conta pelo navegador.")
                return False
            try:
                self._aceitar(self._api.renovar(refresh, self._aparelho))
            except ErroNpap as e:
                if e.rede:
                    self._sem_comunicacao()
                    return True
                self._falha(e)
                return False
        if self._sessao is None:
            st = self._tentar_abrir()
            if st.estado == SEM_COMUNICACAO:
                self._sem_comunicacao()
            return st.estado in (AUTORIZADO, SEM_COMUNICACAO)
        try:
            self._api.sinal_de_vida(self._acesso or "", self._sessao)
            if self.situacao.estado != AUTORIZADO:
                self._definir(AUTORIZADO, "Conectado. Licença ativa.")
            return True
        except ErroNpap as e:
            if e.rede:
                self._sem_comunicacao()
                return True
            if e.codigo in ("STALE_GENERATION", "SESSION_CLOSED", "NO_SESSION", "SESSION_BUSY"):
                self._sessao = None  # a próxima volta reabre
                return True
            if e.codigo == "UNAUTHORIZED":
                self._renovar_em = 0.0  # acesso venceu: renova na próxima volta
                return True
            self._falha(e)
            return False

    def _sem_comunicacao(self) -> None:
        resta = self.liberada_por
        self._definir(SEM_COMUNICACAO,
                      f"Sem comunicação com o servidor. Liberado por mais {int(-(-resta // 60))} min; tentando reconectar…"
                      if resta > 0 else "Sem comunicação com o servidor. Operações bloqueadas até reconectar…", "NETWORK")

    def _falha(self, e: ErroNpap) -> Situacao:
        c = e.codigo
        if c == "CLIENT_TOO_OLD":
            return self._definir(NEGADO, e.mensagem, c)
        self._armazem.limpar()
        self._esquecer()
        if c in ("NO_LICENSE", "LICENSE_INVALID"):
            return self._definir(NEGADO, f"Esta conta não tem licença ativa do {self._programa}.", c)
        if c == "DEVICE_LIMIT_REACHED":
            return self._definir(NEGADO, "A licença já está no limite de computadores. "
                                         "Fale com o suporte para liberar um computador.", c)
        if c == "DEVICE_REVOKED":
            return self._definir(NEGADO, "Este computador foi bloqueado para a sua conta.", c)
        if c == "REFRESH_TOKEN_REUSED":
            return self._definir(ENTRAR, "Acesso encerrado por segurança. Entre de novo pelo navegador.", c)
        return self._definir(ENTRAR, "Sua sessão foi encerrada ou expirou. Entre de novo pelo navegador.", c)

    def _definir(self, estado: str, mensagem: str, codigo: str | None = None) -> Situacao:
        st = Situacao(estado, mensagem, codigo)
        self.situacao = st
        if self.ao_mudar:
            try:
                self.ao_mudar(st)
            except Exception:
                pass  # falha de quem escuta não derruba o ciclo
        return st


def criar(produto: str, programa: str, versao: str) -> GuardaLicenca:
    """Guarda de licença do programa. produto = id do produto no site (lib/products.js) e em npap.product."""
    return GuardaLicenca(ClienteNpap(servidor(programa), produto, versao), ArmazemToken(programa),
                         identidade_aparelho(produto, programa), programa)
