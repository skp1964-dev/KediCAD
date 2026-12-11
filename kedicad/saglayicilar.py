"""Which service answers: the provider catalog and the model selection.

WHY THIS FILE EXISTS. KediCAD drives the Claude Code CLI, and that CLI only
speaks the Anthropic Messages API. Claude and DeepSeek serve that format
natively; GitHub Copilot, OpenCode Go and OpenRouter do not. Those go through
a local Anthropic-format gateway (see gecidevi.py), which is why a provider
here is one of two kinds:

  "anthropic"  the CLI talks to the endpoint directly
               (Claude subscription, or any ANTHROPIC_BASE_URL the user set)
  "gecidevi"   the CLI talks to the local gateway, which translates to the
               provider's own API

NOTHING here imports FreeCAD or PySide: the catalog and the selection rules
are pure data so the test suite can check them without a GUI.

Model ids are the PROVIDER's ids, not aliases. They are passed to the gateway
verbatim; the panel lists a curated set and config.ProviderModel may be set to
anything else by hand when a provider ships a new model.
"""

from __future__ import annotations

from dataclasses import dataclass

# The name the CLI is told to use when a gateway is in front of it. It only
# has to start with "claude-" (the CLI validates that) and match the
# model_name in the generated gateway config. Keeping it CONSTANT means a CLI
# that resolves the "sonnet" alias to a newer id cannot silently miss the
# gateway mapping.
GATEWAY_MODEL = "claude-sonnet-4-6"


@dataclass(frozen=True)
class Saglayici:
    kimlik: str                  # stored in config ("Provider")
    ad: str                      # what the panel shows
    tur: str                     # "anthropic" | "gecidevi"
    onek: str = ""               # LiteLLM model prefix, e.g. "github_copilot/"
    anahtar_ortami: str = ""     # env var that carries the API key
    anahtar_gerekli: bool = False
    modeller: tuple = ()         # (model_id, label)
    not_: str = ""

    def litellm_modeli(self, model: str) -> str:
        return f"{self.onek}{model}"


SAGLAYICILAR = (
    Saglayici(
        "anthropic", "Claude", "anthropic",
        modeller=(("opus", "Opus"), ("sonnet", "Sonnet")),
        not_="The Claude Code subscription path. Unchanged.",
    ),
    Saglayici(
        "copilot", "GitHub Copilot", "gecidevi",
        onek="github_copilot/",
        modeller=(
            ("claude-sonnet-5.5", "Claude Sonnet 5.5"),
            ("claude-opus-4.8", "Claude Opus 4.8"),
            ("claude-haiku-latest", "Claude Haiku (latest)"),
            ("gpt-5.5", "GPT-5.5"),
            ("gpt-5.3-codex", "GPT-5.3 Codex"),
            ("gemini-3.1-pro", "Gemini 3.1 Pro"),
            ("grok-latest", "Grok (latest)"),
        ),
        not_="Uses the GitHub sign-in already on this machine "
             "(opencode / LiteLLM token), or GITHUB_COPILOT_TOKEN_DIR.",
    ),
    Saglayici(
        "opencode", "OpenCode Go", "gecidevi",
        onek="opencode_go/", anahtar_ortami="OPENCODE_API_KEY",
        anahtar_gerekli=True,
        modeller=(
            ("glm-5.3-flash", "GLM 5.3 Flash"),
            ("glm-5.4", "GLM 5.4"),
            ("kimi-k3", "Kimi K3"),
            ("kimi-k3.1-pro", "Kimi K3.1 Pro"),
            ("qwen3.8-max", "Qwen3.8 Max"),
            ("qwen3.8-flash", "Qwen3.8 Flash"),
            ("minimax-m4", "MiniMax M4"),
            ("deepseek-v4-pro", "DeepSeek V4 Pro"),
            ("deepseek-v4-flash", "DeepSeek V4 Flash"),
            ("gpt-6-luna", "GPT-6 Luna"),
            ("claude-haiku-5-5", "Claude Haiku 5.5"),
        ),
        not_="Needs a key from opencode.ai/console (the app login is not "
             "enough for the API).",
    ),
    Saglayici(
        "deepseek", "DeepSeek", "gecidevi",
        onek="deepseek/", anahtar_ortami="DEEPSEEK_API_KEY",
        anahtar_gerekli=True,
        modeller=(
            ("deepseek-chat", "DeepSeek Chat"),
            ("deepseek-reasoner", "DeepSeek Reasoner"),
        ),
        not_="Pay-as-you-go. DeepSeek also serves the Anthropic format "
             "directly, but going through the gateway keeps model choice "
             "exact.",
    ),
    Saglayici(
        "openrouter", "OpenRouter", "gecidevi",
        onek="openrouter/", anahtar_ortami="OPENROUTER_API_KEY",
        anahtar_gerekli=True,
        modeller=(
            ("anthropic/claude-sonnet-4.5", "Claude Sonnet 4.5"),
            ("anthropic/claude-opus-4.5", "Claude Opus 4.5"),
            ("deepseek/deepseek-chat", "DeepSeek Chat"),
            ("openai/gpt-5.1", "GPT-5.1"),
            ("google/gemini-3-pro", "Gemini 3 Pro"),
            ("qwen/qwen3-coder", "Qwen3 Coder"),
        ),
        not_="Pay-as-you-go. Model ids are OpenRouter's (vendor/model).",
    ),
)

VARSAYILAN_SAGLAYICI = "anthropic"


def bul(kimlik: str) -> Saglayici:
    """The provider record, or the default when the id is unknown."""
    for s in SAGLAYICILAR:
        if s.kimlik == kimlik:
            return s
    return SAGLAYICILAR[0]


def secim_kodu(kimlik: str, model: str) -> str:
    """One string for the combo box / config: "provider|model"."""
    return f"{kimlik}|{model}"


def secim_coz(kod: str) -> tuple[str, str]:
    """("provider", "model") from a stored code; tolerant of junk."""
    if not kod or "|" not in kod:
        return VARSAYILAN_SAGLAYICI, ""
    kimlik, model = kod.split("|", 1)
    return bul(kimlik).kimlik, model


def model_etiketi(kimlik: str, model: str) -> str:
    s = bul(kimlik)
    for mid, etiket in s.modeller:
        if mid == model:
            return f"{s.ad} · {etiket}"
    return f"{s.ad} · {model}"


def gecidevi_mi(kimlik: str) -> bool:
    return bul(kimlik).tur == "gecidevi"


def cli_modeli(kimlik: str, model: str) -> str:
    """The value for `--model`.

    Anthropic providers keep their own ids/aliases. Everything behind the
    gateway is told the constant name, because the gateway maps it.
    """
    s = bul(kimlik)
    if s.tur == "anthropic":
        return model or "opus"
    return GATEWAY_MODEL


def gecerli_model(s: Saglayici, model: str) -> str:
    """The chosen model, or the provider's first one when empty/unknown."""
    if model and (not s.modeller or model in [m[0] for m in s.modeller]):
        return model
    return s.modeller[0][0] if s.modeller else model
