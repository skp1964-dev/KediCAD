"""The local Anthropic-format gateway for non-Claude providers.

WHY A GATEWAY AT ALL. KediCAD drives the Claude Code CLI, and that CLI speaks
only the Anthropic Messages API: `--model`, `--input-format stream-json` and
the thinking blocks it parses all assume it. GitHub Copilot, OpenCode Go and
OpenRouter speak OpenAI's format instead, so something has to translate.

LiteLLM does that translation, and it already implements the two hard cases:
the GitHub Copilot token exchange (github_copilot) and OpenCode Go's per-model
upstream protocol (opencode_go). Re-implementing either inside the addon
would be a much larger and more fragile surface, so this module treats
LiteLLM as a managed subprocess:

    Claude Code CLI  ->  127.0.0.1:<port> (Anthropic /v1/messages)
                     ->  LiteLLM
                     ->  the provider's own API

Lifecycle: started on demand, kept across turns (the CLI process is long
lived), restarted when the provider or model changes, stopped when FreeCAD
exits. Nothing is written to a shared /tmp; the generated config lives in the
addon's private temp folder and contains no key (LiteLLM reads keys from the
environment it is started with).
"""

from __future__ import annotations

import atexit
import json
import os
import secrets
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from . import config, log, saglayicilar

_BASLANGIC_BEKLEME = 90.0     # seconds; uvx may have to fetch litellm once
_DURUM = None                 # (imza, base_url, token, Popen | None)


class GecideviHatasi(RuntimeError):
    """The gateway could not be started; the message is user-facing."""


def _bos_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _komut() -> list[str]:
    """The command that runs `litellm`, in order of preference.

    KEDICAD_LITELLM lets a user point at a specific install (a venv of their
    own, a distro package). uvx is the fallback because uv is common and
    `pip install --user` often is not allowed inside FreeCAD's Python.
    """
    acik = os.environ.get("KEDICAD_LITELLM", "").strip()
    if acik and os.path.exists(acik):
        return [acik]
    bulunan = shutil.which("litellm")
    if bulunan:
        return [bulunan]
    uvx = shutil.which("uvx")
    if uvx:
        return [uvx, "--quiet", "--from", "litellm[proxy]", "litellm"]
    uv = shutil.which("uv")
    if uv:
        return [uv, "tool", "run", "--from", "litellm[proxy]", "litellm"]
    raise GecideviHatasi(
        "LiteLLM bulunamadi / not found.\n"
        "Install it once, then try again:\n"
        '  pip install "litellm[proxy]"\n'
        "or install uv (uvx is used automatically), or point KEDICAD_LITELLM "
        "at a litellm executable.")


def _copilot_token_dir() -> str:
    """A directory LiteLLM can read a GitHub token from.

    Order: an explicit GITHUB_COPILOT_TOKEN_DIR, then LiteLLM's own shared
    sign-in, then the GitHub login the user ALREADY has from opencode. The
    last one is what makes Copilot work without a second device flow -- the
    token is copied into the addon's 0600 folder, not linked to opencode.
    """
    acik = os.environ.get("GITHUB_COPILOT_TOKEN_DIR", "").strip()
    if acik and (Path(acik) / "access-token").is_file():
        return acik

    litellm_dir = Path.home() / ".config" / "litellm" / "github_copilot"
    if (litellm_dir / "access-token").is_file():
        return str(litellm_dir)

    for yol in (Path.home() / ".local" / "share" / "opencode" / "auth.json",
                Path.home() / ".config" / "opencode" / "auth.json"):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
            token = str((veri.get("github-copilot") or {}).get("access") or "")
        except (OSError, ValueError):
            continue
        if not token:
            continue
        hedef = config.veri_dizini() / "gecidevi" / "copilot"
        hedef.mkdir(parents=True, exist_ok=True)
        dosya = hedef / "access-token"
        dosya.write_text(token, encoding="utf-8")
        try:
            os.chmod(dosya, 0o600)
        except OSError:
            pass
        return str(hedef)

    raise GecideviHatasi(
        "GitHub Copilot oturumu bulunamadi / no GitHub sign-in found.\n"
        "Sign in once (any of these works):\n"
        "  - opencode with the GitHub Copilot provider, or\n"
        "  - litellm's Copilot login, or\n"
        "  - set GITHUB_COPILOT_TOKEN_DIR to a folder holding an "
        "'access-token' file.")


def _yaml(s: saglayicilar.Saglayici, model: str, master: str,
          oturum: str = "") -> str:
    """The LiteLLM config for ONE model.

    The upstream id and the key are the only things that change between
    providers; the public name is always GATEWAY_MODEL so the CLI can be told
    a fixed, valid `claude-*` id.
    """
    litellm_model = s.litellm_modeli(model)
    satirlar = [
        "model_list:",
        f"  - model_name: {saglayicilar.GATEWAY_MODEL}",
        "    litellm_params:",
        f"      model: {litellm_model}",
    ]
    if s.kimlik == "copilot":
        # The token comes from GITHUB_COPILOT_TOKEN_DIR (see _copilot_token_dir).
        pass
    elif s.anahtar_ortami:
        # BY REFERENCE: the key is passed in the gateway's environment, so it
        # never lands in this file (the folder is 0700, but a secret on disk
        # is still a secret on disk).
        satirlar.append(f"      api_key: os.environ/{s.anahtar_ortami}")
    if s.kimlik == "opencode":
        # OpenCode Go REFUSES a request without x-opencode-session (400
        # MissingSessionID). Claude Code's own session header is not
        # forwarded by the gateway, so the gateway supplies one: stable for
        # the life of this gateway (= one chat window), which is what Go
        # asks for (routing + prompt caching).
        satirlar.append("      extra_headers:")
        satirlar.append(f"        x-opencode-session: {oturum or uuid.uuid4().hex}")
    satirlar += [
        "general_settings:",
        f"  master_key: {master}",
        "",
    ]
    return "\n".join(satirlar)


def _saglikli(port: int) -> bool:
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health/liveliness", timeout=2) as r:
            return 200 <= r.status < 300
    except (urllib.error.URLError, OSError):
        return False


def _durdur() -> None:
    global _DURUM
    if not _DURUM:
        return
    proc = _DURUM[3]
    _DURUM = None
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:                                            # noqa: BLE001
        try:
            proc.kill()
        except Exception:                                        # noqa: BLE001
            pass


atexit.register(_durdur)


def durdur() -> None:
    """Stop the gateway (provider/model change, or FreeCAD shutting down)."""
    _durdur()


def hazirla() -> tuple[str, str]:
    """Ensure the gateway runs for the current selection.

    Returns (base_url, token) for the CLI environment. Raises GecideviHatasi
    with a message meant for the user.
    """
    global _DURUM

    kimlik, model = config.saglayici_secimi()
    s = saglayicilar.bul(kimlik)
    if s.tur != "gecidevi":
        raise GecideviHatasi(f"{s.ad} does not need the gateway")

    imza = (kimlik, model)
    if _DURUM and _DURUM[0] == imza and _DURUM[3] and _DURUM[3].poll() is None:
        if _saglikli(int(_DURUM[1].rsplit(":", 1)[1])):
            return _DURUM[1], _DURUM[2]

    _durdur()

    anahtar = config.anahtar(kimlik)
    if s.anahtar_gerekli and not anahtar:
        raise GecideviHatasi(
            f"{s.ad}: API anahtari yok / no API key.\n"
            f"Set {s.anahtar_ortami} in the environment, or paste the key "
            f"from the KediCAD menu (Model API key...).")

    token = secrets.token_hex(16)
    port = _bos_port()
    cfg = config.gecici_dizini() / "gecidevi.yaml"
    cfg.write_text(_yaml(s, model, token, uuid.uuid4().hex),
                   encoding="utf-8")
    try:
        os.chmod(cfg, 0o600)
    except OSError:
        pass

    ortam = os.environ.copy()
    ortam["LITELLM_LOG"] = "ERROR"
    if s.anahtar_ortami and anahtar:
        ortam[s.anahtar_ortami] = anahtar
    if s.kimlik == "copilot":
        ortam["GITHUB_COPILOT_TOKEN_DIR"] = _copilot_token_dir()

    komut = _komut() + ["--config", str(cfg), "--host", "127.0.0.1",
                        "--port", str(port)]
    log.ayik(f"gateway: {' '.join(komut)}")
    kayit = config.gecici_dizini() / "gecidevi.log"
    try:
        log_dosya = open(kayit, "wb")
    except OSError:
        log_dosya = subprocess.DEVNULL
    try:
        proc = subprocess.Popen(komut, env=ortam, stdout=log_dosya,
                                stderr=subprocess.STDOUT,
                                start_new_session=True)
    except OSError as e:
        if log_dosya is not subprocess.DEVNULL:
            log_dosya.close()
        raise GecideviHatasi(f"LiteLLM baslatilamadi / failed to start: {e}")
    if log_dosya is not subprocess.DEVNULL:
        log_dosya.close()          # the child holds its own dup

    base = f"http://127.0.0.1:{port}"
    bitis = time.time() + _BASLANGIC_BEKLEME
    while time.time() < bitis:
        if proc.poll() is not None:
            kuyruk = ""
            try:
                kuyruk = kayit.read_text(errors="replace")[-600:]
            except OSError:
                pass
            raise GecideviHatasi(
                f"LiteLLM exited (code {proc.returncode}).\n{kuyruk}")
        if _saglikli(port):
            _DURUM = (imza, base, token, proc)
            return base, token
        time.sleep(0.25)

    _durdur()
    raise GecideviHatasi(
        f"LiteLLM {int(_BASLANGIC_BEKLEME)} s icinde hazir olmadi "
        f"/ did not become ready.\n{cfg}")
