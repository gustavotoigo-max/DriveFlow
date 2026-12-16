"""Atualização automática, igual em todos os softwares e nas duas marcas (sem Qt).

- Nexotool: pergunta ao site (`/api/atualizacoes/<Executavel>`) e só aceita o manifesto
  assinado com a chave Ed25519 do portal. Releases `<produto>-vX.Y.Z` no win-portal.
- Datarestore: lê os releases públicos do repositório de downloads do software
  (tag `vX.Y.Z`, sem rascunhos nem pré-releases) e usa o SHA-256 que o GitHub calcula.

Nos dois casos o arquivo baixado só é executado se o SHA-256 conferir. Nenhum dado do
usuário é enviado. Espelha o UpdateService.cs do portal (versões C#).
"""
from __future__ import annotations

import base64
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

PORTAL = "https://win-portal.vercel.app"
CHAVE_PUBLICA_PORTAL = "MCowBQYDK2VwAyEAC+1kqNJbb/JCHz/x8RP64ch6D+J1jE/lTisaei7rPWs="
TIPO_MANIFESTO = "winportal-update-v1"
TEMPO_LIMITE = 20
TAMANHO_MAXIMO = 600 * 1024 * 1024


class ErroAtualizacao(Exception):
    """Mensagem pronta para mostrar ao usuário."""


@dataclass(frozen=True)
class Arquivo:
    nome: str
    url: str
    tamanho: int
    sha256: str


@dataclass(frozen=True)
class Versao:
    numero: str
    novidades_url: str
    instalador: Arquivo
    portatil: Arquivo | None = None


@dataclass(frozen=True)
class Canal:
    """De onde vêm as versões. Use `Canal.da_marca(...)`."""

    marca: str
    executavel: str          # nome do .exe sem extensão, ex.: "GeradorListagem"
    repositorio_downloads: str = ""   # Datarestore: "gustavotoigo-max/GeradorListagem-download"

    @staticmethod
    def da_marca(marca: str, executavel: str, repositorio_downloads: str = "") -> "Canal":
        if marca == "datarestore" and not repositorio_downloads:
            raise ValueError("A versão Datarestore precisa do repositório público de downloads.")
        return Canal(marca, executavel, repositorio_downloads)


def numeros(texto: str) -> tuple[int, int, int] | None:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (texto or "").strip())
    return tuple(map(int, m.groups())) if m else None


def json_canonico(dado) -> bytes:
    """Igual ao canonicalJson do portal: chaves ordenadas, sem espaços, sem escapar acentos."""
    return json.dumps(dado, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def assinatura_valida(manifesto: dict, assinatura_b64: str, chave_b64: str = CHAVE_PUBLICA_PORTAL) -> bool:
    try:
        from cryptography.hazmat.primitives.serialization import load_der_public_key

        chave = load_der_public_key(base64.b64decode(chave_b64))
        chave.verify(base64.b64decode(assinatura_b64), json_canonico(manifesto))
        return True
    except Exception:
        return False


def _baixar_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "marca-ui-atualizador", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def _sha_do_digest(digest: str | None) -> str | None:
    m = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", digest or "")
    return m.group(1).lower() if m else None


def _arquivo(dado) -> Arquivo | None:
    if not isinstance(dado, dict):
        return None
    sha = str(dado.get("sha256") or "").lower()
    if not dado.get("url") or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    return Arquivo(str(dado.get("name") or ""), str(dado["url"]), int(dado.get("size") or 0), sha)


def versao_do_manifesto(resposta: dict, executavel: str, atual: str) -> Versao | None:
    manifesto, assinatura = resposta.get("manifest"), resposta.get("signature")
    if not isinstance(manifesto, dict) or not isinstance(assinatura, str) or not assinatura_valida(manifesto, assinatura):
        raise ErroAtualizacao("A resposta do servidor de atualizações não tem uma assinatura válida.")
    if manifesto.get("kind") != TIPO_MANIFESTO or str(manifesto.get("executable", "")).lower() != executavel.lower():
        raise ErroAtualizacao("O servidor de atualizações respondeu por outro aplicativo.")
    ultima = manifesto.get("latest")
    if not isinstance(ultima, dict):
        return None
    nova = numeros(str(ultima.get("version", "")))
    if not nova or nova <= (numeros(atual) or (0, 0, 0)):
        return None
    instalador, portatil = _arquivo(ultima.get("installer")), _arquivo(ultima.get("portable"))
    if not instalador:
        return None
    return Versao(".".join(map(str, nova)), str(ultima.get("notes_url") or ""), instalador, portatil)


def versao_dos_releases(releases: list, executavel: str, atual: str) -> Versao | None:
    melhor: tuple[tuple[int, int, int], dict] | None = None
    for r in releases or []:
        n = numeros(r.get("tag_name", ""))
        if r.get("draft") or r.get("prerelease") or not n or n <= (numeros(atual) or (0, 0, 0)):
            continue
        if melhor is None or n > melhor[0]:
            melhor = (n, r)
    if not melhor:
        return None
    n, r = melhor
    anexos = {a.get("name"): a for a in r.get("assets", [])}

    def arq(nome):
        a = anexos.get(nome)
        sha = _sha_do_digest(a.get("digest")) if a else None
        return Arquivo(nome, a["browser_download_url"], int(a.get("size") or 0), sha) if a and sha else None

    instalador = arq(f"{executavel}-Setup.exe")
    if not instalador:
        return None
    return Versao(".".join(map(str, n)), str(r.get("html_url") or ""), instalador, arq(f"{executavel}.exe"))


def verificar(canal: Canal, atual: str) -> Versao | None:
    """Versão nova ou None. Erros de rede sobem como exceção: quem chama decide calar."""
    if canal.marca == "nexotool":
        url = f"{PORTAL}/api/atualizacoes/{urllib.request.quote(canal.executavel)}?versao={atual}"
        return versao_do_manifesto(_baixar_json(url), canal.executavel, atual)
    url = f"https://api.github.com/repos/{canal.repositorio_downloads}/releases?per_page=30"
    return versao_dos_releases(_baixar_json(url), canal.executavel, atual)


def instalado() -> bool:
    """Instalado pelo instalador (Inno Setup deixa unins000.exe) ou executável avulso."""
    return bool(glob.glob(str(Path(sys.executable).parent / "unins*.exe")))


def baixar(versao: Versao, executavel: str, progresso: Callable[[float], None] | None = None,
           cancelado: Callable[[], bool] | None = None) -> Path:
    arquivo = versao.instalador if instalado() or not versao.portatil else versao.portatil
    if arquivo.tamanho > TAMANHO_MAXIMO:
        raise ErroAtualizacao("O arquivo da atualização é grande demais.")
    pasta = Path(tempfile.gettempdir()) / "MarcaUi" / "Atualizacoes" / f"{executavel}-{versao.numero}"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / arquivo.nome
    parcial = destino.with_name(destino.name + ".part")
    sha = hashlib.sha256()
    req = urllib.request.Request(arquivo.url, headers={"User-Agent": "marca-ui-atualizador"})
    with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as resposta, open(parcial, "wb") as f:
        total = int(resposta.headers.get("Content-Length") or arquivo.tamanho or 0)
        feito = 0
        while True:
            if cancelado and cancelado():
                f.close()
                parcial.unlink(missing_ok=True)
                raise ErroAtualizacao("Download cancelado.")
            bloco = resposta.read(1 << 16)
            if not bloco:
                break
            f.write(bloco)
            sha.update(bloco)
            feito += len(bloco)
            if progresso and total:
                progresso(feito / total)
    if sha.hexdigest() != arquivo.sha256:
        parcial.unlink(missing_ok=True)
        raise ErroAtualizacao("O arquivo baixado não confere com a versão publicada. Tente de novo mais tarde.")
    os.replace(parcial, destino)
    return destino


def aplicar(baixado: Path) -> bool:
    """Inicia a atualização. True = o programa deve fechar agora (a versão nova reabre)."""
    if instalado() or baixado.name.lower().endswith("-setup.exe"):
        try:
            subprocess.Popen([str(baixado), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RELAUNCH"],
                             close_fds=True)
            return True
        except OSError as erro:
            if getattr(erro, "winerror", None) == 1223:  # permissão de administrador recusada
                return False
            raise
    atual = Path(sys.executable)
    antigo = atual.with_name(atual.name + ".old")
    antigo.unlink(missing_ok=True)
    os.replace(atual, antigo)
    try:
        import shutil

        shutil.copy2(baixado, atual)
    except Exception:
        os.replace(antigo, atual)
        raise
    subprocess.Popen([str(atual)], cwd=str(atual.parent), close_fds=True)
    return True


def limpar_versao_anterior() -> None:
    """Apaga o `.old` deixado pela atualização do executável avulso."""
    try:
        Path(sys.executable + ".old").unlink(missing_ok=True)
    except OSError:
        pass
