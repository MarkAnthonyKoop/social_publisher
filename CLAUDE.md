# CLAUDE.md — social_publisher

Agent-only notes for modifying this package. Read `README.md` first (esp. §3 the manager
contract and §4 architecture). Universal rules: `~/CLAUDE.md`. Machine notes: `~/claude/CLAUDE.md`.

## What this package is — and is not
It is the **hub + contract** of the marketing toolkit: the `Post`/`PostResult` model, the
platform registry, and the concurrent fan-out. It is **not** a platform client and **not** a
scheduler.

- Platform-specific API code → the relevant `*_manager` sibling. Never add `requests`-to-
  LinkedIn here.
- Scheduling, drip campaigns, content calendar, chatbot → `marketing_manager` sibling. This
  package is stateless and "post now."
- Keep `model.py` **dependency-free** — both the orchestrator and every leaf import it; a dep
  here is a dep everywhere.

## The contract is load-bearing — don't break it silently
`model.Post` / `model.PostResult` field names travel over the subprocess boundary as JSON. If
you rename/remove a field, every `*_manager` that emits it breaks. Add fields (with defaults)
rather than changing existing ones; `from_dict` already ignores unknown keys so new fields are
backward-compatible. If you change the contract, update README §3 and bump thinking about all
managers in the registry.

## Adding a platform = registry row + a manager, nothing here
The registry (`PLATFORMS`) is the **only** place that enumerates platforms. To add one: write
the sibling manager (reuse `contract.add_post_args`/`run_post`), then add one `Platform(...)`
row. Don't special-case a platform inside `publish.py` — if a platform needs special dispatch,
that's a smell; push it into the manager.

## Transport is subprocess, on purpose — don't "optimize" to imports
See README §4. In-process imports would couple every platform's deps into one process and let a
hung platform hang the orchestrator. The thread-per-platform + subprocess design is the point.
If you think you need in-process, you probably want to call `post_one` from your own code — it's
already the single-platform entry point.

## Files stay small and single-purpose
Every file is <130 lines. `model` (contract), `registry` (catalog), `publish` (dispatch),
`contract` (manager glue), `__main__` (CLI) — five clean responsibilities. No `utils.py`. No
work in `__init__.py`.

## Run the tests
```bash
PYTHONPATH=~/claude python3 -m pytest ~/claude/social_publisher/tests/ -q
```
All tests are offline — `subprocess.run` is stubbed so no real manager or network is touched.
A bug fix gets a regression test in the matching `test_*.py`. Keep them deterministic.

## Smoke test before declaring done
```bash
PYTHONPATH=~/claude python3 -c "import social_publisher; print('import ok')"
PYTHONPATH=~/claude python3 -m social_publisher platforms
PYTHONPATH=~/claude python3 -m social_publisher post --to all --text hi --dry-run
```
With no managers installed the dry-run shows FAIL "No module named …" per platform — that's the
fan-out working, not a bug. Once managers exist, `--dry-run` should show `skip`/`ok`.

## Python reality on this Mac (2026-06-19)
Only `/usr/bin/python3` (3.9.6) exists; no homebrew/pyenv python. `pytest`/`requests` were
`pip install --user`'d into `~/Library/Python/3.9`. Code targets 3.10+ syntactically but runs on
3.9 because every module does `from __future__ import annotations` (PEP 604 `X | None` stays a
string, never evaluated). Keep that import at the top of every file or 3.9 will choke on the
union annotations.
