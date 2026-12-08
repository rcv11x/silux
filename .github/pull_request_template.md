<!-- English or Spanish, whichever you prefer. -->

## What changes

## How it was checked

- [ ] The suite passes (`QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"`), and ruff with it (`uvx pre-commit run --all-files`).
- [ ] Each new test was seen failing without the change.
- [ ] A visual change was checked in a screenshot.
- [ ] If a dump's pages change, `tools/update_screen_references.py` was run and its diff reviewed.
- [ ] `python3 tools/comprobar_privacidad.py` passes, and nobody and no specific machine is named in code or comments.
- [ ] A change users will notice has its line under «Sin publicar» in `CHANGELOG.md`, and what it fixes is gone from `docs/pendientes.md`.
