# How to build a `*_manager` platform package (authoritative spec)

This is the contract + conventions every social platform manager in `~/claude` must follow so
it plugs into `social_publisher`'s fan-out and matches the toolkit's house style. The reference
implementation is **`~/claude/bluesky_manager/`** — copy its idioms exactly.

## House conventions (from ~/CLAUDE.md and sibling packages)
- Flat sibling dir under `~/claude/<platform>_manager/`. Files ≤200 lines, one focus each.
- Every `.py` starts with `from __future__ import annotations` (this Mac runs Python 3.9; PEP 604
  `X | None` must stay an un-evaluated annotation string).
- Layout: `__init__.py` (thin re-export, has `__version__`), `__main__.py` (argparse CLI, one
  handler per subcommand), `auth.py` (resolve creds from env, never prompt), focused modules
  (`post.py`, `feed.py`/`scrape.py`, etc.), `pyproject.toml`, `install.sh` (copy bluesky's),
  `tests/` (offline, `requests`/`subprocess` mocked), `README.md`, `CLAUDE.md`.
- HTTP via `requests`. Raise a package-specific `<Platform>Error(RuntimeError)` on API errors
  with `HTTP {code}: {body[:300]}`.

## The post contract (non-negotiable — this is how fan-out calls you)
Your CLI MUST expose: `python3 -m <pkg> post --json --text "…" [--media P]… [--link U] [--title T] [--tag G]… [--dry-run]`
and print exactly ONE `PostResult` JSON object as the LAST stdout line. Reuse the glue:

```python
from social_publisher.contract import add_post_args, run_post
from social_publisher.model import Post, PostResult
from . import auth, post as post_mod

PLATFORM = "<key>"   # must match the registry key

def _do_post(post: Post, dry_run: bool) -> PostResult:
    if not auth.have_creds():
        return PostResult.skip(PLATFORM, "no <ENV_VARS> configured")
    if dry_run:
        return PostResult.skip(PLATFORM, f"dry-run: would post {len(post.text)} chars")
    # ... real API call ...
    return PostResult.ok_result(PLATFORM, post_id, web_url)

# in build_parser():
sp = sub.add_parser("post"); add_post_args(sp)
sp.set_defaults(func=lambda a: run_post(PLATFORM, a, _do_post))
```

Rules: `--dry-run` NEVER touches the network. No creds → `PostResult.skip(...)` (NOT a crash).
Any error → `PostResult.fail(...)` (run_post already wraps exceptions). Logs go to stderr.

## Working vs gated
- **Working** (free/open API, runs today): implement real HTTP end-to-end. Tests mock `requests`
  and assert on request shape + parsing.
- **Gated** (needs dev app / paid tier / OAuth review): implement the real HTTP path as best
  known from docs, but `have_creds()` returns False until env vars are set, so `_do_post` cleanly
  skips. ALSO write `research.md` (like `~/claude/suno_client/suno_research.md`): paid vs unpaid
  tiers, exact OAuth scopes, rate limits, approval steps, the precise env vars a human must set,
  and any "browser-driven fallback" if the API is unavailable (cookies via `chrome_auth` sibling,
  or the `~/claude/computer_control/` toolkit).

## Beyond posting
Add platform-native read/scrape commands a marketing manager needs: `feed`/`scrape` (own +
competitor posts, mentions, engagement metrics), normalized to flat dicts. Keep each command
small. Document every command in README §2.

## Done = green
```bash
PYTHONPATH=~/claude python3 -m pytest ~/claude/<pkg>/tests/ -q
PYTHONPATH=~/claude python3 -m <pkg> post --text hi --dry-run --json   # one JSON line, skipped:true
PYTHONPATH=~/claude python3 -m social_publisher post --to <key> --text hi --dry-run  # [skip] …
```
