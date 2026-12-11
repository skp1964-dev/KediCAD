# KediCAD User Guide

This is the user guide for the **Linux port + multi-provider edition** of
KediCAD (this fork). It covers installing it, choosing which AI service
answers, per-provider setup, and what to do when something goes wrong.

If you only read one section, read [Choosing a model](#4-choosing-a-model) —
that is what this fork adds over the upstream addon.

---

## 1. What this edition adds

| Area | Upstream | This edition |
| --- | --- | --- |
| Windows | yes | yes |
| Linux | not supported | `./install.sh`, AppImage or distro build |
| macOS | not supported | expected to work, unverified |
| AI providers | Claude (subscription) only | Claude, GitHub Copilot, OpenCode Go, DeepSeek, OpenRouter |
| Model choice | Opus / Sonnet | provider · model, from a list; any other id by hand |

Everything else — the panel, one-undo-per-turn, the measurement checks,
history, backups, consent — works as upstream documents it.

---

## 2. Requirements

- **FreeCAD 1.1 or newer** (1.0 and older will not work). Tested on the
  27.1 weekly AppImage; 1.1.x is the hard floor.
- **Python 3.11+** — this is FreeCAD's own Python, you do not install it.
- **Claude Code CLI** — the `claude` command, signed in. This is required
  *even if* you never send a request to Anthropic: KediCAD drives that CLI as
  its agent loop, and the CLI is what the providers' APIs are reached through.
  - `npm install -g @anthropic-ai/claude-code`
  - `claude` once, to sign in.
- **LiteLLM** — only for non-Claude providers. See
  [Installing the gateway](#6-installing-the-gateway); it installs itself via
  `uvx` when possible.

---

## 3. Installing

### Windows

```powershell
git clone https://github.com/skp1964-dev/KediCAD.git
cd KediCAD
.\install.ps1
```

### Linux / macOS

```bash
git clone https://github.com/skp1964-dev/KediCAD.git
cd KediCAD
./install.sh
```

`install.sh` options:

| Option | Meaning |
| --- | --- |
| `--freecad-cmd PATH` | Use this FreeCAD console binary (AppImage, custom build) |
| `--force` | Replace a KediCAD link that points somewhere else |
| `--help` | Usage |

What the installer does, in order:

1. Checks that it is really looking at the KediCAD checkout.
2. Asks **FreeCAD itself** for its `Mod` directory
   (`FreeCAD.getUserAppDataDir()/Mod`). That matters because FreeCAD stores
   user data under a version-stamped directory (`v1-1`, `v27-1`, …); hardcoding
   one breaks on the next FreeCAD release.
3. Checks the `claude` command and reports its version.
4. Warns if `ANTHROPIC_API_KEY` is set (see
   [Billing](#8-billing-who-pays)).
5. Creates a **symlink** `Mod/KediCAD -> this checkout`. Nothing is copied, so
   `git pull` updates the addon.

It never deletes a real folder that is in the way: if `Mod/KediCAD` exists as a
directory, it stops and tells you to move it.

### After installing

Restart FreeCAD. Pick **KediCAD** from the workbench list (or press
`Ctrl+Shift+A` if the panel is not open). The panel asks for consent the first
time you send a message.

### Verifying the install

```bash
FreeCADCmd tests/test_yukleme_fc.py     # load + imports + package.xml
FreeCADCmd tests/test_saglayici_fc.py   # provider catalog + gateway config
```

A full pass is `0 basarisiz` (0 failures). Reports are written to
`tests/_son_*.txt` because `freecadcmd` swallows `print()`.

---

## 4. Choosing a model

The **model box** in the panel's top row lists `provider · model`, grouped by
provider with separators:

```
Claude · Opus
Claude · Sonnet
─────────────
Copilot · Claude Sonnet 5.5
Copilot · GPT-5.5
─────────────
OpenCode · GLM 5.3 Flash
...
```

- Picking an entry changes **which service answers** and **which model**.
- The choice is saved and restored on the next start.
- The change applies from the **next message**. An idle CLI process is
  restarted so the new arguments take effect; the conversation continues
  (`--resume`), so context is not lost.
- Switching provider also restarts the local gateway.

**Fast / Deep** (the neighbouring box) is separate: it controls how much the
model thinks, where the provider supports it. It is not a model choice.

### Providers at a glance

| Provider | Kind | Credential | Notes |
| --- | --- | --- | --- |
| **Claude** | direct | your `claude` sign-in | unchanged upstream behaviour |
| **GitHub Copilot** | gateway | the GitHub sign-in already on the machine | no key to type |
| **OpenCode Go** | gateway | `OPENCODE_API_KEY` (Console key) | app login is not enough |
| **DeepSeek** | gateway | `DEEPSEEK_API_KEY` | pay-as-you-go |
| **OpenRouter** | gateway | `OPENROUTER_API_KEY` | pay-as-you-go |

"Gateway" means a local LiteLLM process on `127.0.0.1` that translates the
CLI's Anthropic-format requests into the provider's API. It is started by
KediCAD, is not reachable from the network, and stops when FreeCAD exits.

### Using a model that is not in the list

Providers add models faster than an addon release. The list in
`kedicad/saglayicilar.py` is curated; to use an unlisted id, write the stored
selection directly:

1. Pick any model of the right provider in the box (this sets the provider).
2. Open FreeCAD's parameter editor (**Tools → Edit parameters**) and set
   `BaseApp/Preferences/Mod/KediCAD → ProviderModel` to `provider|model-id`,
   for example `opencode|kimi-k3.1-pro` or `openrouter|z-ai/glm-5.3`.

The id must be valid at that provider; an invalid one shows up as a provider
error in the chat, not a silent fallback.

---

## 5. Per-provider setup

### Claude (default)

Nothing to configure. Requires `claude` signed in.

If `ANTHROPIC_API_KEY` is set in the environment, the CLI bills **that key**
instead of your subscription. Unset it unless that is what you want.

You can also point the Claude path at any Anthropic-compatible endpoint by
exporting `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` before starting
FreeCAD — KediCAD passes the environment through. Note that this is the one
path where KediCAD does not verify the endpoint.

### GitHub Copilot

Copilot needs a GitHub sign-in, not an API key. KediCAD looks for one in this
order:

1. `GITHUB_COPILOT_TOKEN_DIR` — a folder containing a file named
   `access-token`.
2. LiteLLM's own Copilot sign-in:
   `~/.config/litellm/github_copilot/access-token`.
3. **opencode's sign-in**: `~/.local/share/opencode/auth.json`
   (`github-copilot.access`, or `~/.config/opencode/auth.json`).

If found at (3), the token is copied into
`<FreeCAD user data>/KediCAD/gecidevi/copilot/access-token` with mode `0600`
and handed to the gateway. If none is found, the chat reports that no GitHub
sign-in exists and lists these options.

**Which models you can use depends on your Copilot plan**; GitHub enforces it,
not KediCAD. A model outside your plan returns a provider error.

### OpenCode Go

1. Sign in at <https://opencode.ai/console>, subscribe to Go / Go Plus.
2. Create an API key (Console → API). A subscription login in the OpenCode app
   does **not** authenticate the API.
3. Either export it:

   ```bash
   export OPENCODE_API_KEY="oc_..."
   freecad
   ```

   or paste it in FreeCAD: **KediCAD → Model API key… → OpenCode Go**.

OpenCode Go requires a session header on every request
(`x-opencode-session`); the gateway supplies one, stable for the lifetime of
the gateway. Without it the API answers `400 MissingSessionID`.

### DeepSeek

1. Create a key at <https://platform.deepseek.com>.
2. `export DEEPSEEK_API_KEY=...` or **KediCAD → Model API key… → DeepSeek**.
3. Pick `DeepSeek · DeepSeek Chat` (or `Reasoner`).

DeepSeek also serves the Anthropic format natively, but KediCAD routes it
through the gateway so the model box can name exact models.

### OpenRouter

1. Create a key at <https://openrouter.ai/keys>.
2. `export OPENROUTER_API_KEY=...` or **KediCAD → Model API key… →
   OpenRouter**.
3. Model ids are OpenRouter's, `vendor/model` — e.g.
   `anthropic/claude-sonnet-4.5`, `deepseek/deepseek-chat`.

> **Status:** OpenRouter is implemented but was **not live-tested** (no key was
> available when the feature was built). The code path is the same as DeepSeek
> and OpenCode Go, which are tested.

---

## 6. Installing the gateway

Only needed for non-Claude providers. KediCAD tries, in order:

1. `KEDICAD_LITELLM=/path/to/litellm` if set.
2. `litellm` on `PATH`.
3. `uvx --from "litellm[proxy]" litellm`.
4. `uv tool run --from "litellm[proxy]" litellm`.

If none exists, install one:

```bash
pip install "litellm[proxy]"
# or
curl -LsSf https://astral.sh/uv/install.sh | sh   # provides uvx
```

The first non-Claude turn can take up to ~90 seconds while `uvx` fetches
LiteLLM; later turns reuse the cache. If the gateway cannot start, the chat
says why and points at the log (see [Troubleshooting](#9-troubleshooting)).

---

## 7. Keys and where they live

| What | Where |
| --- | --- |
| API keys typed in the app | `<FreeCAD user data>/KediCAD/credentials.json`, mode `0600` |
| Provider key from the environment | used as-is, never copied |
| Copilot GitHub token | `<FreeCAD user data>/KediCAD/gecidevi/copilot/access-token`, `0600` |
| Gateway config | `<addon folder>/.kedicad-tmp/gecidevi.yaml` (no secret; keys are environment references) |
| Gateway log | `<addon folder>/.kedicad-tmp/gecidevi.log` |

`<FreeCAD user data>` is what FreeCAD reports: on Linux
`~/.local/share/FreeCAD/v27-1/KediCAD`, on Windows
`%APPDATA%\FreeCAD\v1-1\KediCAD`.

Keys are deliberately **not** in `user.cfg`: that file is world-readable on
many systems and is included in FreeCAD backups.

Environment variables win over the stored file, so a shell `export` can
override without editing the app.

---

## 8. Billing: who pays

| Selection | Paid by |
| --- | --- |
| Claude | your Claude subscription, unless `ANTHROPIC_API_KEY` is set |
| Copilot | your GitHub Copilot plan |
| OpenCode Go | your Go / Go Plus allowance, then Extra Usage if enabled |
| DeepSeek | your DeepSeek balance (per token) |
| OpenRouter | your OpenRouter balance (per token) |

When a gateway provider is selected, KediCAD **removes `ANTHROPIC_API_KEY`**
from the child process environment for that turn, so a key left in your shell
cannot be billed by accident.

The panel's token counts come from whatever the provider reports. Through a
gateway they can be incomplete or zero; do not use them for accounting —
use the provider's own dashboard.

---

## 9. Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `claude` not found | Install the CLI and run `claude` once to sign in. If it lives elsewhere, set the path in **Edit → Preferences → KediCAD → ClaudeExe**. |
| "LiteLLM not found" | Install it (`pip install "litellm[proxy]"`) or install `uv`. |
| "no API key" | Export the provider's variable or use **KediCAD → Model API key…**. |
| "no GitHub sign-in found" | Sign in with opencode (Copilot provider) or LiteLLM, or set `GITHUB_COPILOT_TOKEN_DIR`. |
| `400 MissingSessionID` from OpenCode | Should not happen (the gateway adds the header); update the addon. |
| Gateway "did not become ready" | Read `<addon>/.kedicad-tmp/gecidevi.log`. Usually a first-run download or a bad key. |
| Model errors on one provider only | The model id is not in your plan or does not exist at that provider. Try another entry. |
| Consent is asked again | Expected when you switch provider — the consent signature covers the service. |
| Nothing happens on send | Check the Report View (**View → Panels → Report View**) and the panel's error line. |

Logs:

- Panel-level: **View → Panels → Report View**.
- Chat logs: the folder button in the panel (opens `KediCAD/LOG`).
- Gateway: `<addon>/.kedicad-tmp/gecidevi.log`.

---

## 10. Data and consent

KediCAD asks for consent inside FreeCAD before the first message and names the
**actual provider** the data will go to. Switching provider changes the
consent signature, so the question is asked again.

What is sent is listed in the dialog; it is the same list upstream documents,
because the provider is the only thing that changes, not the payload. Nothing
is sent while the panel is closed or before you agree.

The models run on the provider's infrastructure and their privacy terms apply
(Anthropic, GitHub, OpenCode, DeepSeek, OpenRouter). KediCAD's own code makes
no other network connection.

---

## 11. Updating and uninstalling

Update:

```bash
cd KediCAD
git pull
```

The addon is linked, so the new code is used on the next FreeCAD start. No
copy step. (Windows: the junction behaves the same.)

Uninstall:

```bash
./install.sh --help    # shows the paths it manages
rm "$(FreeCADCmd -c 'import FreeCAD,os;print(os.path.join(FreeCAD.getUserAppDataDir(),"Mod","KediCAD"))' 2>/dev/null | tail -1)"
```

Your chat logs and backups live in `<FreeCAD user data>/KediCAD` and are not
touched by uninstalling; delete that folder too if you want them gone.

---

## 12. FAQ

**Do I need a Claude subscription to use Copilot or OpenCode?**
You need the Claude Code CLI installed (it is the agent loop), but you do not
need an Anthropic subscription to *use* another provider — a provider
credential replaces it for that turn.

**Can KediCAD use OpenAI directly?**
Only through a provider that speaks OpenAI's API behind the gateway. There is
no built-in `openai` entry because OpenAI has no Anthropic-format endpoint;
add one by extending `kedicad/saglayicilar.py` (see `docs/DESIGN.md`).

**Why does the CLI matter if a gateway translates?**
Because KediCAD's value is the agent loop — stream parsing, session resume,
one-undo-per-turn, the measurement contract. The CLI provides the loop; the
gateway only changes who answers the model call.

**Does switching provider lose my conversation?**
No. The CLI process is restarted with `--resume`, so the session continues.

**Are my API keys sent anywhere?**
Only to the provider they belong to, by the gateway, over the provider's HTTPS
endpoint. They are not written into the gateway config, and not into
`user.cfg`.
