# KediCAD

**An AI assistant that lives inside FreeCAD — and measures its work instead of guessing.**

> **Windows 10 / 11, Linux and macOS.** Linux works via `install.sh` and finds
> `claude` on `PATH`; macOS is expected to work but is not verified yet
> ([#1](https://github.com/furkanbulus123/KediCAD/issues/1)).
>
> **This fork also chooses the provider:** Claude, GitHub Copilot, OpenCode Go,
> DeepSeek or OpenRouter, picked per install from the panel.
> **User guide:** [docs/USER-GUIDE.md](docs/USER-GUIDE.md) ·
> **Design notes:** [docs/DESIGN.md](docs/DESIGN.md)

https://github.com/user-attachments/assets/2cfa3f8e-b67b-40ed-ae7c-c576d6d24644

You draw. You ask. KediCAD continues on the same live document. You keep going.
Nothing is exported, nothing is lost, and every AI step is one `Ctrl+Z` away.

---

## Why KediCAD

- **Verified, not eyeballed.** After every change KediCAD checks the geometry:
  overlapping parts, open shells, invalid solids, volumes. An AI looking at a
  screenshot says "looks fine" — KediCAD measures.
- **One live document.** Hand-made and AI-made features sit in the same model
  tree and stay parametric. Edit either one, any time.
- **One step, one undo.** However many objects an AI turn creates, a single
  `Ctrl+Z` rolls it back.
- **Runs on your Claude subscription.** It drives the official Claude Code
  CLI, so there is no separate API key to manage. Usage is drawn from your
  plan's monthly Agent SDK credit (e.g. $20 on Pro); beyond that, standard
  API rates apply.

| | |
|---|---|
| ![Toy pickup truck built step by step with KediCAD](docs/truck.png) | ![Sailing ship: KediCAD measures the hull and checks every part](docs/ship.png) |
| *A toy pickup truck, built step by step in one live document.* | *A sailing ship: measured part by part, not eyeballed.* |
| ![Alien figurine split into printable parts, overlap-checked](docs/alien.png) | ![A space elevator concept built with KediCAD](docs/space.png) |
| *A 3-part printable figurine, checked for overlaps and fit.* | *A space elevator concept (below).* |

*Not only parts — ideas too. A visual concept of a space elevator: a cable anchored on Earth's north pole, a climber cabin on its way up, a station in geostationary orbit and a counterweight beyond it, with the Moon, planets and a starfield around them. Asked "what is this", KediCAD reads the scene back from the document itself — every part, its size and where it sits.*

## Requirements

- Windows 10 / 11, Linux, or macOS (Linux/macOS support is new — see below)
- [FreeCAD 1.1](https://www.freecad.org/downloads.php) or newer (1.0 and older will not work)
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code), signed in with a Claude Pro or Max plan

> If `ANTHROPIC_API_KEY` is set, the CLI bills that API key instead of your
> subscription. Unset it unless that is what you want.

## Install

Windows:

```powershell
git clone https://github.com/furkanbulus123/KediCAD.git
cd KediCAD
.\install.ps1
```

Linux / macOS:

```bash
git clone https://github.com/furkanbulus123/KediCAD.git
cd KediCAD
./install.sh
```

The script finds FreeCAD, checks the `claude` command and links the folder into
FreeCAD's `Mod` directory. No admin rights needed. Restart FreeCAD and pick
**KediCAD** from the workbench list.

On Linux/macOS, if FreeCAD is not on `PATH` (AppImage, custom build), point the
installer at it:

```bash
./install.sh --freecad-cmd /path/to/FreeCAD.AppImage
```

### Linux / macOS notes

- The installer asks FreeCAD itself where its `Mod` folder is, so the
  version-stamped user directory (`v1-1`, `v27-1`, …) is handled automatically.
- `claude` is found on `PATH` (the native installer and the npm shim both work).
  If yours lives elsewhere, set the full path in
  **Edit → Preferences → KediCAD → claude.exe path**.
- Tested on Ubuntu with the FreeCAD AppImage (27.1 dev build, Python 3.13).
  macOS is expected to work but is not verified yet.

## Usage

Pick **KediCAD** from the workbench list and the panel opens. Click the cat
icon in the toolbar to open it again later.

Want the cat in every workbench, so you can call KediCAD while sketching or in
Part Design? Turn on **KediCAD → Show KediCAD button in every workbench** once
(it is off by default):

![Where to find KediCAD: the cat icon in the FreeCAD toolbar](docs/where_to_find.png)

Then describe what you want:

> *"Add four M3 mounting holes, 5 mm from each corner."*

| Button | What it does |
|---|---|
| **New** | Start a fresh conversation |
| **Undo / Redo** | Step through AI changes |
| **Model** | Opus or Sonnet |
| **History** | Resume a past chat |
| **Fast / Deep** | How much the model thinks |

## Choosing the model

The model box in the panel lists **provider · model**, and the choice is
remembered per install:

| Provider | Reached through | Needs |
| --- | --- | --- |
| **Claude** | the Claude Code subscription, unchanged | `claude` signed in |
| **GitHub Copilot** | local gateway (LiteLLM) | the GitHub sign-in already on the machine |
| **OpenCode Go** | local gateway (LiteLLM) | an OpenCode Console API key (`OPENCODE_API_KEY`) |
| **DeepSeek** | local gateway (LiteLLM) | `DEEPSEEK_API_KEY` |
| **OpenRouter** | local gateway (LiteLLM) | `OPENROUTER_API_KEY` |

The Claude Code CLI only speaks the Anthropic API, so everything except Claude
goes through a local Anthropic-format gateway (LiteLLM) that the addon starts
on demand and stops when FreeCAD exits. Nothing leaves the machine except the
model request itself.

**Installing the gateway.** The first time a non-Claude provider is used, the
addon looks for `litellm` on `PATH`, then `uvx`, then `uv`. If none is present:

```bash
pip install "litellm[proxy]"      # or install uv
```

`KEDICAD_LITELLM=/path/to/litellm` pins a specific executable.

**Keys.** Paste them from **KediCAD → Model API key…** (stored `0600` in the
addon's user-data folder, not in `user.cfg`), or export the environment
variable. Copilot needs no key: the addon reuses the GitHub sign-in that
opencode or LiteLLM already has, or a folder pointed at by
`GITHUB_COPILOT_TOKEN_DIR`.

**Which models.** The list is curated in `kedicad/saglayicilar.py`. Providers
add models faster than an addon release; set `ProviderModel` in
`user.cfg` (`provider|model-id`) to use one that is not in the list.

**Fast / Deep** still controls how much the model thinks, where the provider
supports it. Token and cost figures come from whatever the provider reports;
through a gateway they can be incomplete.

Per-provider setup, keys, troubleshooting and the exact credential search order
are in **[docs/USER-GUIDE.md](docs/USER-GUIDE.md)**. The reasoning behind the
gateway, the constant wire-model name and the consent change is in
**[docs/DESIGN.md](docs/DESIGN.md)**.

## Privacy

KediCAD itself makes no network connections and collects no telemetry. The only
external service is Anthropic, reached through the Claude Code CLI. **Nothing is
sent until you agree:** the first time you send a message, KediCAD asks inside
FreeCAD and lists exactly what goes out:

- your messages,
- a text description of the open document (its name and file path, object
  names, labels, types, sizes, positions and the selection),
- screenshots of the 3D view when it does a visual check,
- after you run code: its output, errors and KediCAD's geometry check results,
- the earlier messages of the same chat.

If that list ever changes, you are asked again. You can withdraw consent at any
time from **KediCAD → Withdraw data-sharing consent**.

KediCAD's Claude session is kept separate from your own Claude Code setup: the
model gets no tools and no file access, and your MCP servers, claude.ai
connectors, settings, hooks and personal `CLAUDE.md` files are not loaded. Code
runs only when you press **Run**, so read it first; a document from someone else
could contain instructions meant for the AI.

Anthropic's [privacy policy](https://www.anthropic.com/legal/privacy) applies to
that data. Everything else stays on your machine, in FreeCAD's user data
folder (`%APPDATA%\FreeCAD\v1-1\KediCAD`), so updating the addon does not
delete it:

- `LOG\` — plain-text chat logs (open them with the **History** button in the panel)
- `backups\` — a copy of your document saved before the first AI change

Delete either folder at any time. (Up to v0.4.0 these lived inside the addon
folder; KediCAD moves them over on first start.)

## Troubleshooting

- **"claude command not found"** — install the CLI
  (`npm install -g @anthropic-ai/claude-code`), run `claude` once to sign in,
  then restart FreeCAD.
- **No KediCAD in the workbench list** — run `.\install.ps1` again and check the
  `[x]` lines; restart FreeCAD.
- **Unexpected API charges** — `ANTHROPIC_API_KEY` is set; see Requirements.
- **Something else** — [open an issue](https://github.com/furkanbulus123/KediCAD/issues)
  with the relevant part of the chat log from `LOG/`.

## Tests & architecture

See [ARCHITECTURE.md](ARCHITECTURE.md). Contributions are welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md).

```powershell
& "C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe" tests\test_yukleme_fc.py
```

## License

[MIT](LICENSE)
