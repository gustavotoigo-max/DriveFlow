"""Licença dos programas Nexotool (sem Qt): ativação com e-mail e chave no site Nexotool.

Só a versão Nexotool pede licença (decisão de 16/12/2026); a Datarestore abre livre — veja `exigida()`.
Segue o contrato de ativação do site (win-portal, docs/CONTRATO-ATIVACAO.md), o mesmo dos outros
programas da loja:

- a pessoa obtém a licença no site (cupom cadastrado no ADM) e recebe uma chave WIN-XXXX-XXXX-XXXX-XXXX;
- o programa pede e-mail e chave uma vez (`POST /api/ativar`) e guarda a resposta assinada (Ed25519)
  em %LOCALAPPDATA%\\Nexotool\\Licencas\\<produto>.dat, cifrada com DPAPI;
- a cada abertura confere a assinatura, o produto e o computador e revalida no site em segundo plano
  (`POST /api/revalidar`); sem internet, continua liberado até `offline_max_days` (30) desde a última validação;
- licença revogada, vencida ou removida do computador no site: bloqueia e pede a chave de novo.

Endereço do site: variável NEXOTOOL_SITE ou `SITE` (chamadas) e `SITE_PAGINAS` (navegador).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import socket
import sys
import threading
import urllib.error
import urllib.request
import uuid
import webbrowser
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .marca import marca_atual

SITE = "https://win-portal.vercel.app"
#: Endereço do site para a pessoa (login e Minha conta só funcionam no domínio principal).
SITE_PAGINAS = "https://www.nexotool.com.br"
#: Identificador do contrato (o mesmo dos outros programas da loja; não muda).
APP_ID = "com.winportal.windowssoftware"
#: Chave pública Ed25519 do site (a mesma que assina as atualizações).
CHAVE_PUBLICA_SITE = "MCowBQYDK2VwAyEAC+1kqNJbb/JCHz/x8RP64ch6D+J1jE/lTisaei7rPWs="
TEMPO_LIMITE = 15
DIAS_OFFLINE = 30
#: Recusas da revalidação que encerram a licença neste computador (as demais são tratadas como falta de rede).
RECUSAS_DEFINITIVAS = {
    "LICENSE_REVOKED", "LICENSE_EXPIRED", "INVALID_LICENSE_STATUS", "INVALID_ACTIVATION", "MACHINE_MISMATCH",
    "INVALID_EMAIL", "SOFTWARE_MISMATCH", "LICENSE_PRODUCT_MISSING", "LICENSE_APP_MISMATCH", "INVALID_SOFTWARE",
}

ATIVAR, AUTORIZADO, SEM_COMUNICACAO = "ativar", "autorizado", "sem_comunicacao"


def exigida() -> bool:
    """A licença só é exigida na marca Nexotool."""
    return marca_atual() == "nexotool"


def site() -> str:
    return (os.environ.get("NEXOTOOL_SITE") or SITE).rstrip("/")


def site_paginas() -> str:
    """Endereço aberto no navegador. O login do site vale só no domínio principal, por isso as páginas
    não usam o endereço das chamadas do programa (win-portal.vercel.app)."""
    return (os.environ.get("NEXOTOOL_SITE") or SITE_PAGINAS).rstrip("/")


def pagina_do_produto(produto: str) -> str:
    """Página do programa no site (onde se obtém a licença com cupom)."""
    return f"{site_paginas()}/pt/solucoes/{produto}"


def pagina_da_conta() -> str:
    """Minha conta: mostra a chave e os computadores ativados."""
    return f"{site_paginas()}/pt/dashboard"


def abrir_no_navegador(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:
        pass


# ------------------------------------------------------------------ assinatura
def json_canonico(dado) -> bytes:
    """Igual ao canonicalJson do site: chaves ordenadas, sem espaços, sem escapar acentos."""
    return json.dumps(dado, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def assinatura_valida(licenca: dict, assinatura_b64: str, chave_b64: str | None = None) -> bool:
    try:
        from cryptography.hazmat.primitives.serialization import load_der_public_key

        chave = load_der_public_key(base64.b64decode(chave_b64 or CHAVE_PUBLICA_SITE))
        chave.verify(base64.b64decode(assinatura_b64), json_canonico(licenca))
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ computador
def id_do_computador() -> str:
    """SHA-256 do MachineGuid do Windows (o site guarda só este valor)."""
    bruto = _machine_guid() or _id_substituto()
    return hashlib.sha256(f"{APP_ID}|{bruto}".encode()).hexdigest()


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


def _id_substituto() -> str:
    arq = _pasta_licencas() / "computador.id"
    try:
        if arq.is_file():
            return arq.read_text().strip()
        arq.parent.mkdir(parents=True, exist_ok=True)
        novo = uuid.uuid4().hex
        arq.write_text(novo)
        return novo
    except OSError:
        return socket.gethostname()


def _pasta_licencas() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "Nexotool" / "Licencas"


def _sistema() -> dict:
    return {"os": platform.platform(), "arch": platform.machine(), "python": platform.python_version()}


# ------------------------------------------------------------------ arquivo local
class ArquivoLicenca:
    """Resposta assinada do site, cifrada com DPAPI no Windows (só o mesmo usuário lê)."""

    def __init__(self, produto: str, arquivo: Path | None = None):
        self.caminho = arquivo or (_pasta_licencas() / f"{produto}.dat")
        self._entropia = f"Nexotool|{produto}|licenca|v1".encode()

    def carregar(self) -> dict | None:
        try:
            if not self.caminho.is_file():
                return None
            dados = self.caminho.read_bytes()
            if sys.platform == "win32":
                dados = _dpapi(dados, self._entropia, proteger=False)
            valor = json.loads(dados.decode("utf-8"))
            return valor if isinstance(valor, dict) else None
        except Exception:
            return None  # corrompido ou de outro usuário: pede a chave de novo

    def salvar(self, resposta: dict) -> None:
        dados = json.dumps(resposta, ensure_ascii=False).encode("utf-8")
        if sys.platform == "win32":
            dados = _dpapi(dados, self._entropia, proteger=True)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.caminho.with_suffix(".tmp")
        tmp.write_bytes(dados)
        os.replace(tmp, self.caminho)

    def apagar(self) -> None:
        try:
            self.caminho.unlink(missing_ok=True)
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
    if not f(ctypes.byref(entrada), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(saida)):
        raise OSError("DPAPI falhou")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(saida.pbData)


# ------------------------------------------------------------------ site
class SemComunicacao(Exception):
    """Sem internet, site fora do ar ou resposta inesperada (tentar de novo depois)."""


class Recusa(Exception):
    """O site respondeu e recusou (chave errada, revogada, limite de computadores...)."""

    def __init__(self, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.codigo, self.mensagem = codigo, mensagem


def _datas(texto) -> datetime | None:
    if not texto:
        return None
    try:
        d = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


MENSAGENS = {
    "INVALID_LICENSE_KEY": "Chave não encontrada. Confira a chave em Minha conta, no site.",
    "INVALID_EMAIL": "Este e-mail não é o da licença. Use o e-mail da sua conta no site.",
    "INVALID_SOFTWARE": "Esta chave é de outro programa.",
    "SOFTWARE_MISMATCH": "Esta chave é de outro programa.",
    "LICENSE_PRODUCT_MISSING": "Esta chave é de outro programa.",
    "LICENSE_APP_MISMATCH": "Esta chave é de outro programa.",
    "LICENSE_REVOKED": "Esta licença foi cancelada.",
    "LICENSE_EXPIRED": "Esta licença venceu. Obtenha uma nova no site.",
    "INVALID_LICENSE_STATUS": "Esta licença não está ativa.",
    "ACTIVATION_LIMIT_REACHED": "A licença já está ativada no número máximo de computadores. "
                                "Libere um computador em Minha conta, no site.",
    "INVALID_ACTIVATION": "A ativação deste computador foi removida no site. Ative de novo.",
    "MACHINE_MISMATCH": "A licença pertence a outro computador.",
}


class ClienteSite:
    """Chamadas ao site (sem estado)."""

    def __init__(self, base: str | None = None):
        self.base = (base or site()).rstrip("/")

    def ativar(self, corpo: dict) -> dict:
        return self._enviar("/api/ativar", corpo)

    def revalidar(self, corpo: dict) -> dict:
        return self._enviar("/api/revalidar", corpo)

    def _enviar(self, caminho: str, corpo: dict) -> dict:
        req = urllib.request.Request(self.base + caminho, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/json",
                                              "User-Agent": "marca-ui-licenca"})
        try:
            with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as resp:
                texto = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code >= 500:
                raise SemComunicacao(f"O site respondeu com erro {e.code}.") from None
            texto = e.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as e:
            raise SemComunicacao(str(getattr(e, "reason", e))) from None
        try:
            r = json.loads(texto)
        except ValueError:
            raise SemComunicacao("Resposta inesperada do site.") from None
        if not isinstance(r, dict):
            raise SemComunicacao("Resposta inesperada do site.")
        if not r.get("ok"):
            codigo = str(r.get("code") or "DENIED")
            raise Recusa(codigo, MENSAGENS.get(codigo) or str(r.get("message") or "O site recusou a licença."))
        return r


# ------------------------------------------------------------------ licença
@dataclass(frozen=True)
class Situacao:
    estado: str
    mensagem: str
    codigo: str | None = None


class Licenca:
    """Mantém o programa liberado. `ao_mudar(situacao)` pode ser chamado de outra thread
    (a interface precisa repassar para a thread da tela)."""

    def __init__(self, produto: str, programa: str, versao: str, cliente: ClienteSite | None = None,
                 arquivo: ArquivoLicenca | None = None, computador: str | None = None,
                 agora: Callable[[], datetime] | None = None, chave_publica: str | None = None):
        self.produto, self.programa, self.versao = produto, programa, versao
        self._site = cliente or ClienteSite()
        self._arquivo = arquivo or ArquivoLicenca(produto)
        self._computador = computador or id_do_computador()
        self._agora = agora or (lambda: datetime.now(timezone.utc))
        self._chave = chave_publica
        self._trava = threading.RLock()
        self._resposta: dict | None = None
        self.situacao = Situacao(ATIVAR, "Informe o e-mail e a chave da licença.")
        self.ao_mudar: Callable[[Situacao], None] | None = None

    # consulta
    @property
    def autorizada(self) -> bool:
        return self.situacao.estado == AUTORIZADO

    @property
    def email(self) -> str | None:
        lic = (self._resposta or {}).get("license") or {}
        return lic.get("email")

    # abertura
    def retomar(self, revalidar_em_fundo: bool = True) -> Situacao:
        """Confere a licença salva. Dentro do prazo offline libera na hora e revalida no site em segundo plano;
        fora do prazo, só libera se o site confirmar. Também serve para "Tentar de novo"."""
        with self._trava:
            resposta = self._arquivo.carregar()
            if resposta is None:
                return self._definir(ATIVAR, "Informe o e-mail e a chave da licença.")
            erro = self._conferir(resposta)
            if erro:
                self._arquivo.apagar()
                return self._definir(ATIVAR, erro, "LOCAL")
            self._resposta = resposta
            if self._dentro_do_prazo(resposta):
                st = self._definir(AUTORIZADO, "Licença ativa.")
                if revalidar_em_fundo:
                    threading.Thread(target=self.revalidar, daemon=True, name="licenca").start()
                    return st
        return self.revalidar()

    def revalidar(self) -> Situacao:
        with self._trava:
            resposta = self._resposta
            if resposta is None:
                return self.situacao
            lic = resposta.get("license") or {}
            corpo = {"license_id": lic.get("license_id"), "activation_id": lic.get("activation_id"),
                     "software": self.produto, "email": lic.get("email"), "machine_id": self._computador,
                     "software_version": self.versao, "system_info": _sistema()}
            try:
                nova = self._site.revalidar(corpo)
            except SemComunicacao:
                if self._dentro_do_prazo(resposta):
                    return self._definir(AUTORIZADO, "Licença ativa (sem conferir no site agora).")
                return self._definir(SEM_COMUNICACAO, "Conecte-se à internet para confirmar a licença "
                                                      f"(fica liberada por até {DIAS_OFFLINE} dias sem internet).")
            except Recusa as e:
                if e.codigo in RECUSAS_DEFINITIVAS:
                    self._esquecer()
                    return self._definir(ATIVAR, e.mensagem, e.codigo)
                return self._definir(AUTORIZADO if self._dentro_do_prazo(resposta) else SEM_COMUNICACAO,
                                     e.mensagem, e.codigo)
            erro = self._conferir(nova, email=lic.get("email"))
            if erro:
                return self._definir(SEM_COMUNICACAO if not self._dentro_do_prazo(resposta) else AUTORIZADO, erro)
            self._arquivo.salvar(nova)
            self._resposta = nova
            return self._definir(AUTORIZADO, "Licença ativa.")

    def ativar(self, email: str, chave: str) -> Situacao:
        """Primeira ativação neste computador (precisa de internet)."""
        email, chave = (email or "").strip().lower(), (chave or "").strip().upper()
        if "@" not in email or "." not in email.split("@")[-1]:
            return self._definir(ATIVAR, "Informe um e-mail válido.", "EMAIL")
        if not chave:
            return self._definir(ATIVAR, "Informe a chave da licença.", "CHAVE")
        corpo = {"app_id": APP_ID, "software": self.produto, "email": email, "license_key": chave,
                 "machine_id": self._computador, "machine_name": socket.gethostname(),
                 "software_version": self.versao, "system_info": _sistema()}
        with self._trava:
            try:
                resposta = self._site.ativar(corpo)
            except SemComunicacao:
                return self._definir(ATIVAR, "Sem comunicação com o site. Verifique a internet e tente de novo.",
                                     "NETWORK")
            except Recusa as e:
                return self._definir(ATIVAR, e.mensagem, e.codigo)
            erro = self._conferir(resposta, email=email)
            if erro:
                return self._definir(ATIVAR, erro, "LOCAL")
            self._arquivo.salvar(resposta)
            self._resposta = resposta
            return self._definir(AUTORIZADO, "Licença ativada.")

    def remover(self) -> None:
        """Esquece a licença neste computador (para usar outra chave). A ativação continua no site."""
        with self._trava:
            self._esquecer()
            self._definir(ATIVAR, "Informe o e-mail e a chave da licença.")

    def fechar(self) -> None:
        """Nada a encerrar no site (mantido por compatibilidade com a janela)."""

    # regras
    def _conferir(self, resposta: dict, email: str | None = None) -> str | None:
        """Mensagem do problema, ou None se a resposta assinada vale para este produto e computador."""
        lic, assinatura = resposta.get("license"), resposta.get("signature")
        if not resposta.get("ok") or str(resposta.get("status")).upper() != "ACTIVE" or not isinstance(lic, dict) \
                or not isinstance(assinatura, str):
            return "Licença inválida. Ative de novo."
        if not assinatura_valida(lic, assinatura, self._chave):
            return "Licença inválida ou corrompida. Ative de novo."
        if lic.get("app_id") != APP_ID or lic.get("product_id") != self.produto:
            return "Esta licença é de outro programa."
        if lic.get("machine_id") != self._computador:
            return "A licença pertence a outro computador. Ative de novo."
        if email and str(lic.get("email") or "").lower() != email.lower():
            return "O e-mail não corresponde à licença."
        if lic.get("revoked") or str(lic.get("status")).upper() == "REVOKED":
            return MENSAGENS["LICENSE_REVOKED"]
        vence = _datas(lic.get("expires_at_utc"))
        if vence and vence < self._agora():
            return MENSAGENS["LICENSE_EXPIRED"]
        return None

    def _dentro_do_prazo(self, resposta: dict) -> bool:
        lic = resposta.get("license") or {}
        if not lic.get("offline_allowed", True):
            return False
        ref = _datas(lic.get("last_validation_utc") or lic.get("last_server_validation_utc") or lic.get("issued_at_utc"))
        if ref is None:
            return False
        try:
            dias = int(lic.get("offline_max_days", DIAS_OFFLINE))
        except (TypeError, ValueError):
            dias = DIAS_OFFLINE
        agora = self._agora()
        return ref - timedelta(days=1) <= agora <= ref + timedelta(days=max(0, dias))

    def _esquecer(self) -> None:
        self._arquivo.apagar()
        self._resposta = None

    def _definir(self, estado: str, mensagem: str, codigo: str | None = None) -> Situacao:
        self.situacao = Situacao(estado, mensagem, codigo)
        if self.ao_mudar:
            self.ao_mudar(self.situacao)
        return self.situacao


def criar(produto: str, programa: str, versao: str) -> Licenca:
    return Licenca(produto, programa, versao)
