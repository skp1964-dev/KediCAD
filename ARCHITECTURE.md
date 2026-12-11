# Architecture

KediCAD is a pure-Python FreeCAD 1.1 addon. The panel talks to the Claude Code
CLI; code the model writes runs inside the live FreeCAD document.

```
InitGui.py  ->  kedicad/ui/dock.py  ->  kedicad/conversation.py
                                         |-> kedicad/transport/   (claude.exe, stream-json)
                                         |-> kedicad/execution/   (run, verify, measure)
                                         '-> kedicad/context/     (document -> text)

kedicad/saglayicilar.py   catalog: which provider/model answers
kedicad/gecidevi.py       local Anthropic-format gateway (LiteLLM), non-Claude only
```

**Layer rule:** only `kedicad/ui/` imports QtWidgets. `execution/` and
`context/` use only the FreeCAD API, so they are tested headless with
`freecadcmd`.

## Key decisions

- **One AI turn = one undo step.** `executor.py` wraps each code block in a
  persistent FreeCAD transaction; an exception aborts it, so the document is
  never half-modified.
- **Verify by measurement, not by looking.** After every run `dogrulama.py`
  checks the touched objects: valid topology, per-solid volume sign (catches
  inside-out solids that `isValid()` accepts), closed shells, mesh
  printability, and overlaps between parts. Screenshots are only used where
  measurement cannot answer.
- **Measurement helpers in the model's namespace** (`olcum.py`, `islem.py`,
  `kesif.py`): `cakisma_kontrol`, `olc`, `mesafe`, `saglik`, `simetri`,
  `kesif`, `mesh_onar`, `birlestir`... They wrap FreeCAD/OCC calls the model
  used to write by hand.
- **Honest reports.** A check that did not run is listed as NOT RUN, never
  counted as passed.
- **Your own edits are safe.** The panel's Undo refuses to undo a change that
  is not the AI's.
- **Backups.** Before the first AI change in a document a copy is saved to
  `.kedicad-backups/`.
- **The CLI is the agent loop; the provider is swappable.** KediCAD drives the
  Claude Code CLI, which speaks only the Anthropic API. Claude and any
  user-supplied `ANTHROPIC_BASE_URL` go direct; Copilot, OpenCode Go, DeepSeek
  and OpenRouter go through a local LiteLLM gateway started by the addon
  (`gecidevi.py`). `--model` is a constant `claude-*` name behind the gateway,
  so the mapping cannot drift with a CLI release.
- **Consent names the actual provider.** The consent signature covers the
  service, so switching provider asks again (`izin.servis_adi()`).

Providers and the Linux port are documented in depth in
[docs/DESIGN.md](docs/DESIGN.md); end-user steps are in
[docs/USER-GUIDE.md](docs/USER-GUIDE.md).

## Tests

`tests/test_*_fc.py` run headless:

```powershell
& "C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe" tests\test_dogrulama_fc.py
```

Each suite writes `tests/_son_<name>.txt` with a pass/fail summary.
