# Design Notes: Linux port and multi-provider models

This document explains **why** the fork is built the way it is, for the two
features that extend upstream KediCAD:

1. **Linux support** (installer, Claude CLI discovery, cross-platform paths).
2. **Provider and model selection** — GitHub Copilot, OpenCode Go, DeepSeek,
   OpenRouter, alongside Claude — and the local gateway that makes it work.

It is written for whoever maintains this next: the constraints, the decisions
rejected, the invariants that must not be broken, and where the seams are.

---

## 1. The constraint everything follows from

KediCAD is not an API client. It drives the **Claude Code CLI** as a
long-lived subprocess and reads its `stream-json` output:

```
KediCAD  --argv/stdin-->  claude CLI  --HTTPS-->  model API
         <--stream-json--
```

The CLI is where the agent loop lives: `--input-format stream-json` (a turn
per stdin line), `--session-id` / `--resume` (conversation continuity),
`--include-partial-messages` (thinking and text deltas), `--tools ""` (the
model gets no tools of its own), `--append-system-prompt-file` (the CAD
contract). KediCAD's panel, undo, measurement and logging all sit on that
stream.

**The CLI speaks exactly one API format: Anthropic Messages.** It is not
provider-agnostic. Any other provider therefore has to be presented to it in
that format.

Corollary: "support OpenAI/Copilot" is not a matter of swapping a key. It is
a protocol translation problem, plus an authentication problem, plus a model
naming problem.

---

## 2. Decision log

### D1 — Do not reimplement the agent loop

Rejected: bypass the CLI and call provider APIs directly from the panel.

Reason: the loop is not a thin wrapper. Session resume, partial-message
streaming, thinking blocks, the CLI's own consent/isolation flags
(`--strict-mcp-config`, `--setting-sources project`, the `CLAUDE_CODE_*`
environment), and the exact event schema KediCAD parses are all CLI
behaviour. Replacing it would mean re-implementing and re-verifying all of
it, and would diverge from every upstream fix.

Consequence: providers must speak Anthropic's format to the CLI.

### D2 — Translate locally, not per provider in KediCAD

Two ways to give the CLI an Anthropic endpoint:

| Option | Verdict |
| --- | --- |
| Each provider's native Anthropic endpoint, when it has one | Good, but only DeepSeek and OpenCode Go have one |
| A translation proxy in front of the provider | Needed for the rest |

KediCAD uses a proxy for **every** non-Claude provider, including the two
that have native endpoints. Reason: one code path, one place where model
naming, keys, headers and errors are handled. DeepSeek's native endpoint
also maps `claude-*` names to its own models, which would make the model box
lie about what is running.

### D3 — LiteLLM as the proxy, managed as a subprocess

Rejected: a built-in Anthropic↔OpenAI translator.

Reasons, in order of weight:

1. **GitHub Copilot auth** is not a key. It is a GitHub OAuth token exchanged
   for a short-lived Copilot token, with specific headers, token refresh and
   plan entitlements. LiteLLM has a maintained `github_copilot` provider.
2. **OpenCode Go** selects an upstream protocol per model and requires
   `x-opencode-session`. LiteLLM has a maintained `opencode_go` provider.
3. Both are exercised by more users than this fork has.

What KediCAD keeps ownership of: which provider/model is selected, how
credentials are found, when the gateway runs, and what the user sees when it
fails. LiteLLM is an implementation detail behind `gecidevi.py`.

Cost: an external dependency (~150 MB first fetch). Mitigated by
`uvx`/`uv` auto-detection and a clear error naming the install command.

### D4 — One constant wire model name behind the gateway

`--model sonnet` is resolved by the CLI to a concrete id
(`claude-sonnet-4-6` at the time of writing). That id can change with a CLI
release, and the gateway config is keyed by name. If the mapping missed, the
gateway would return "model not found" — a confusing failure far from the
cause.

Decision: behind the gateway, `--model` is always
`saglayicilar.GATEWAY_MODEL = "claude-sonnet-4-6"`, and the gateway maps that
one name to the selected upstream model. The name only has to start with
`claude-`, which the CLI requires.

Invariant: **the gateway config's `model_name` and `GATEWAY_MODEL` are the
same string.** Changing one without the other breaks every gateway provider.

### D5 — The selection is one string, with a backwards-compatible default

Stored as `ProviderModel = "provider|model"`. An empty value means
"Claude with the legacy `Model` key", so an existing `user.cfg` keeps working
untouched and the upgrade cannot strand a user on an unknown provider.

For Claude, `Model` stays authoritative (`saglayici_secimi()` reads it); for
other providers the composite key is authoritative.

### D6 — Model lists are curated, not fetched

Fetching per provider would add network calls at startup, per-provider
pagination, and a failure mode that looks like "no models". The list is data
in `kedicad/saglayicilar.py`; `ProviderModel` accepts any id for the cases the
list does not cover.

Trade-off accepted: a new model needs an addon edit (or a manual
`ProviderModel`) rather than appearing by itself.

### D7 — Keys are not in `user.cfg`

`user.cfg` is world-readable on many Linux setups and is included in FreeCAD
backups. Keys typed in the app go to
`<user data>/KediCAD/credentials.json` with mode `0600`, next to the chat
logs. The gateway config never contains a key: it references the environment
(`api_key: os.environ/OPENCODE_API_KEY`) and the key is passed in the
gateway's environment.

Environment variables take precedence over the file, so a shell export can
override without editing the app.

### D8 — Remove `ANTHROPIC_API_KEY` for gateway turns

If a gateway provider is selected and `ANTHROPIC_API_KEY` were still in the
child environment, a misrouted request could be billed to the user's Anthropic
key. The variable is removed for those turns. The subscription login itself is
not used either, because the gateway credential replaces it.

### D9 — Consent names the provider

`izin.py` used to hardcode "Anthropic". Naming the wrong company would be
worse than not asking, so `izin.servis_adi()` derives the name from the
selection, and the consent signature (a hash of service + data kinds) changes
when the provider changes. Result: **switching provider re-asks for consent**,
which is the documented intent of the signature scheme.

### D10 — Linux install links, never copies

`install.sh` creates a symlink into `Mod`, matching `install.ps1`'s junction.
One source of truth, `git pull` is the update, and no stale duplicate can
shadow the live addon. It refuses to delete a real directory, because that
could be a user's work.

---

## 3. Architecture

```
                    ┌──────────────────────────────┐
   FreeCAD GUI      │ kedicad/ui/dock.py           │  model box, consent,
                    │   (only layer importing Qt)  │  history, status line
                    └──────────────┬───────────────┘
                                   │
                    ┌──────────────▼───────────────┐
                    │ kedicad/conversation.py      │
                    │  context → prompt, run code  │
                    └──────┬───────────────┬───────┘
                           │               │
          ┌────────────────▼───┐      ┌────▼─────────────────┐
          │ transport/         │      │ execution/           │
          │  argv, stream-json │      │  run, verify, measure│
          └────────┬───────────┘      └──────────────────────┘
                   │
        ┌──────────▼──────────────┐
        │ claude CLI (subprocess) │
        └──────────┬──────────────┘
                   │  Anthropic Messages API
        ┌──────────▼──────────────┐        ┌────────────────────────┐
        │ provider kind?          │        │ kedicad/saglayicilar.py│
        │  anthropic → direct     │◄───────┤  catalog + selection   │
        │  gecidevi → 127.0.0.1   │        └────────────────────────┘
        └──────────┬──────────────┘
                   │
        ┌──────────▼──────────────┐        ┌────────────────────────┐
        │ kedicad/gecidevi.py     │        │ LiteLLM (subprocess)   │
        │  start/stop/health      ├───────►│  /v1/messages → provider│
        └─────────────────────────┘        └───────────┬────────────┘
                                                       │ HTTPS
                                            ┌──────────▼────────────┐
                                            │ Copilot / OpenCode Go │
                                            │ DeepSeek / OpenRouter │
                                            └───────────────────────┘
```

Layer rule is unchanged: only `ui/` imports QtWidgets. `saglayicilar.py` is
pure data so tests can load it without FreeCAD.

---

## 4. Selection model

```
user.cfg  ProviderModel = "opencode|glm-5.3-flash"
             │
             ▼
config.saglayici_secimi() ──► ("opencode", "glm-5.3-flash")
             │                      │
             │                      ├─► saglayicilar.cli_modeli()  → "--model claude-sonnet-4-6"
             │                      └─► gecidevi._yaml()          → "model: opencode_go/glm-5.3-flash"
             │
             └─► izin.servis_adi()  → "OpenCode Go, through a local gateway ..."
```

Rules (enforced in `saglayicilar.py`, covered by
`tests/test_saglayici_fc.py`):

- Unknown provider id → `anthropic`.
- Unknown/empty model → the provider's first model.
- `anthropic` never stores a model id in `ProviderModel`; it keeps `Model`.
- `cli_modeli()` returns the provider's id for `anthropic`, and
  `GATEWAY_MODEL` for every gateway provider.

---

## 5. Gateway lifecycle

```
hazirla() ─┬─ selection == running selection and process alive and healthy?
           │        └─ yes → return the existing (base_url, token)
           │
           ├─ stop the old process
           ├─ resolve the credential (see §6)      ── missing → GecideviHatasi
           ├─ write <addon>/.kedicad-tmp/gecidevi.yaml  (no secret inside)
           ├─ Popen(litellm --config ... --host 127.0.0.1 --port <free>)
           ├─ poll /health/liveliness until ready (max 90 s)
           └─ cache (selection, base_url, token, Popen)
```

Properties:

- **Port**: an ephemeral free port, chosen by binding port 0 and reading it.
  No fixed port can collide with another tool.
- **Master key**: a random token per gateway instance. It is the
  `ANTHROPIC_AUTH_TOKEN` the CLI sends and the `master_key` in the config, so
  another local process cannot use the gateway without it.
- **Lifetime**: started on demand inside `process._ortam()`, kept across turns
  (the CLI process is long-lived), restarted when the selection changes, and
  terminated by `atexit` when FreeCAD exits.
- **Health check before reuse**: a cached gateway whose process died or stopped
  answering is discarded, not reused.
- **Failure evidence**: the child's output goes to `gecidevi.log`; an early
  exit includes its tail in the exception, so the panel shows the reason
  instead of a timeout.

Timing note: the first non-Claude turn can take up to ~90 s while `uvx` fetches
LiteLLM. That number is `_BASLANGIC_BEKLEME`, chosen to cover a cold download
on a slow link.

---

## 6. Credentials

Resolution order, per provider:

**GitHub Copilot** (`_copilot_token_dir`) — a *token folder*, because
LiteLLM reads `access-token` from a directory:

1. `GITHUB_COPILOT_TOKEN_DIR` (explicit).
2. `~/.config/litellm/github_copilot/` (LiteLLM's own sign-in).
3. `~/.local/share/opencode/auth.json` or `~/.config/opencode/auth.json`,
   key `github-copilot.access` → copied to
   `<user data>/KediCAD/gecidevi/copilot/access-token` (0600).

Copy vs link: a copy keeps working if opencode is uninstalled or rotates its
store, and avoids handing LiteLLM a path into another app's data. The cost is
that a *rotated* GitHub token needs a re-copy — Copilot access tokens do not
expire on a short cycle, so this is acceptable. If it ever becomes a problem,
re-resolve on a 401.

**Keyed providers** (OpenCode Go, DeepSeek, OpenRouter) —
`config.anahtar(id)`:

1. The provider's environment variable (`OPENCODE_API_KEY`,
   `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`).
2. `credentials.json` (written by **KediCAD → Model API key…**, mode 0600).

The key is injected into the gateway's environment only; the YAML references
it. That keeps secrets out of a file that might be copied into a bug report.

---

## 7. Failure handling

| Failure | Where it is caught | What the user sees |
| --- | --- | --- |
| No `litellm`/`uv` | `_komut()` | the install command |
| No key | `hazirla()` | the env var name + the menu path |
| No GitHub sign-in | `_copilot_token_dir()` | the three ways to sign in |
| Gateway exits at start | `hazirla()` poll loop | exit code + log tail |
| Gateway never ready | `hazirla()` deadline | timeout + config path |
| Provider rejects the model | LiteLLM → HTTP error → CLI | the provider's message in the chat |

`GecideviHatasi` is caught separately in
`transport.KaliciTransport.tur_gonder`, so the panel shows the sentence without
a `could not send request:` prefix or a traceback.

No fallback to Claude is attempted. A silent provider switch would send the
user's data somewhere they did not choose.

---

## 8. Linux port

### 8.1 Installer

`install.sh` is a POSIX counterpart of `install.ps1`, not a translation of its
flags. It keeps the same guarantees (link, never delete a real folder, no admin
rights) and adds what Windows does not need:

- **FreeCAD probing** is data-driven: each candidate is executed with
  `-c 'import FreeCAD; print("KEDICAD_MARK=" + ...)'`, and the result is read
  from the **marked line**, not the last line. FreeCAD starts every installed
  addon before running `-c`, and addons print at startup — the first version
  of this probe read `AICopilot module loaded.` as the Mod path.
- **AppImage**: `freecad.appimage -c ...` runs console mode, so an AppImage is
  a valid `--freecad-cmd` without extracting it.
- **Versioned Mod dir**: resolved by asking FreeCAD, never hardcoded. FreeCAD
  renumbers this directory across releases (`v1-1`, `v27-1`, …).

### 8.2 Claude CLI discovery (`locate.py`)

On Windows `claude` on PATH is a `.cmd` shim and the real `claude.exe` sits
beside it. On POSIX the PATH entry *is* the executable. The lookup now accepts
the PATH hit as-is; the `.exe` probes remain for Windows.

### 8.3 Cross-platform details

- **Log folder** (`ui/dock.py`): `os.startfile` → `xdg-open`/`open`/`explorer`.
- **Fonts** (`execution/islem.py`): XDG font dir, then `fc-match`, because
  distros put DejaVu in different places (`/usr/share/fonts/TTF`,
  `/usr/share/fonts/dejavu`, …).

### 8.4 Test portability

FreeCAD 27.x ships Python 3.13 and numpy 2.x, and its `freecadcmd` no longer
injects `App` into the script namespace. The suite now states those as
requirements rather than as the developer's machine:

- Python `>= 3.11`, not `== 3.11`.
- `import FreeCAD as App` in the panel test.
- numpy version check is version-agnostic.
- Case-insensitive filename test is skipped on case-sensitive filesystems.
- Layout test sets the document width explicitly: Qt defers a shown
  `QTextEdit`'s resize, so `processEvents()` could return before the geometry
  landed and the measurement used the previous width.

---

## 9. CLI compatibility fix

`claude` 2.1.126 rejects `--append-system-prompt` together with
`--append-system-prompt-file` ("Cannot use both"), which made every turn exit
with code 1. The contract is ~27k characters, so passing it as an argument is
what makes Windows hit its ~32k command-line limit — the split existed for a
reason.

Design: `_sistem_dosyasi()` writes **guide + separator + contract** into one
short-lived file in the addon's private temp folder and only
`--append-system-prompt-file` is passed. Same content reaches the model, one
flag, no argument-length risk.

---

## 10. Test strategy

| Layer | Test | Needs |
| --- | --- | --- |
| Catalog, selection, YAML, key handling, transport wiring, consent naming | `tests/test_saglayici_fc.py` (45 checks) | FreeCAD console only |
| Load, imports, `package.xml`, argv/env | `tests/test_yukleme_fc.py` | FreeCAD console |
| Provider end-to-end (gateway + CLI + parsing + execution) | `tests/test_tam_tur_fc.py` (201 checks) | a provider credential, network |
| Everything else (part, sketch, CAM, measurement, undo, panel) | `tests/test_*_fc.py` | FreeCAD console |

Network-free tests deliberately do **not** start LiteLLM: a unit test that
downloads a proxy is not a unit test. The gateway is exercised by the
end-to-end suite, run once per provider when credentials exist.

Verification record for this feature (2026-12-11):

- `test_tam_tur_fc.py`: **201/0** for GitHub Copilot (`claude-sonnet-5.5`),
  **201/0** for OpenCode Go (`glm-5.3-flash`), **201/0** for DeepSeek
  (`deepseek-chat`).
- `test_saglayici_fc.py`: 45/0.
- Full suite otherwise green on FreeCAD 27.1 / Python 3.13 / Linux.
- OpenRouter: implemented, **not** live-tested (no credential available).

---

## 11. Known limits

- **Anthropic does not support non-Claude models through the CLI.** This path
  works because providers and LiteLLM emulate the format; a CLI change can
  break it. The end-to-end suite is the alarm.
- **Vision / screenshots** depend on the provider supporting image blocks in
  that format; not all do. The visual-check feature is off upstream anyway.
- **Token and cost reporting** is whatever the provider returns. Through the
  gateway it can be zero or partial; the panel is not an accounting tool.
- **No tool use by design** (`--tools ""`). Providers with tool-calling
  requirements are unaffected because KediCAD never asks for tools.
- **Curated model lists** age; see D6.
- **macOS** is expected to work and is untested.

---

## 12. Extending

### Add a provider

1. Add a `Saglayici(...)` entry in `kedicad/saglayicilar.py`:
   `kimlik`, `ad`, `tur="gecidevi"`, the LiteLLM `onek`, the key's env var
   name, and a model list.
2. If it needs a key, nothing else: `config.anahtar()` and the menu pick it up
   from `anahtar_gerekli` / `anahtar_ortami`.
3. If it needs a special header or auth shape, add it to `gecidevi._yaml()`
   (the OpenCode `x-opencode-session` block is the pattern) or to the
   environment in `hazirla()`.
4. Add a case to `tests/test_saglayici_fc.py` and run the end-to-end suite
   with a credential.

### Add a model

Add `("model-id", "Label")` to the provider's `modeller` tuple. For a one-off,
set `ProviderModel = "provider|model-id"` — no code change.

### Change when the gateway restarts

`gecidevi.hazirla()` keys its cache on `(provider, model)`. Any additional
input that changes the generated config (a new header, a region, a base URL)
must be added to that signature, or the gateway will keep serving the old
config.

---

## 13. Files this feature touches

| File | Role |
| --- | --- |
| `kedicad/saglayicilar.py` | catalog, selection rules, wire-name mapping |
| `kedicad/gecidevi.py` | gateway lifecycle, credential resolution, YAML |
| `kedicad/config.py` | `ProviderModel`, key storage |
| `kedicad/transport/process.py` | child environment (gateway credentials) |
| `kedicad/transport/transport.py` | `--model`, gateway errors, prompt file |
| `kedicad/ui/dock.py` | provider model box, status line |
| `kedicad/commands.py`, `InitGui.py` | "Model API key…" menu entry |
| `kedicad/izin.py` | consent names the actual provider |
| `install.sh` | POSIX installer |
| `tests/test_saglayici_fc.py` | the network-free suite for all of the above |
