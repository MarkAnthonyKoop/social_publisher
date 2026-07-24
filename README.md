# social_publisher

Broadcast **one** piece of content to **many** social platforms **at once**. This is the hub
of Mark's marketing toolkit: it defines the contract every platform manager speaks (`Post` in,
`PostResult` out) and runs the concurrent fan-out that posts everywhere simultaneously.

It is invokable as a CLI (`python3 -m social_publisher …`) and as a Python package. It does
**no** platform-specific work itself — each platform is a sibling `*_manager` package. Adding a
platform is "write the manager + add one registry row"; nothing in this package changes.

Status: **working** (core + contract + fan-out), v0.1.0, tested 2026-06-19 (19 unit tests pass).
Not yet under git at this level.

---

## 1. User manual

### Install
```bash
~/claude/social_publisher/install.sh      # pip install -e . (pure stdlib, no deps)
```

### List what it can post to
```bash
python3 -m social_publisher platforms
```
Shows each platform key, whether it's `working` (free/open API, runs today) or `gated` (needs a
developer app / paid tier), its character limit, and media rules.

### Broadcast a post
```bash
# To specific platforms
python3 -m social_publisher post --to bluesky,mastodon,linkedin \
    --text "We just shipped v2. Here's what's new →" \
    --link "https://example.com/v2"

# To every working (free) platform, with an image
python3 -m social_publisher post --to working \
    --text "Behind the scenes from today's shoot" \
    --media ~/Pictures/shoot.jpg

# To everything we know about
python3 -m social_publisher post --to all --text "Happy Friday!" --dry-run
```

`--dry-run` validates and shows intent without posting. `--text-file PATH` reads a long body
from a file. `--tag funk --tag doommetal` adds hashtags. `--json` prints machine-readable
results (what `marketing_manager` consumes).

Output is one line per platform:
```
[ ok ] bluesky      https://bsky.app/profile/…/post/…
[ ok ] mastodon     https://mastodon.social/@…/…
[skip] linkedin     no LINKEDIN_TOKEN configured — see linkedin_manager
[FAIL] x            rate limited (429)
```
`ok` = posted, `skip` = declined cleanly (unconfigured/dry-run), `FAIL` = real error. The
process exits non-zero if any platform truly failed (skips don't count).

### Python API
```python
from social_publisher import Post, fan_out

results = fan_out(
    Post(text="long version for everyone",
         link="https://example.com",
         overrides={"x": "<280-char version>"}),   # per-platform copy
    platforms=["bluesky", "mastodon", "x"],
)
for r in results:
    print(r.platform, r.ok, r.url or r.error)
```

---

## 2. Reference

### CLI
`python3 -m social_publisher {platforms|post} …`

| `post` flag | Meaning |
| --- | --- |
| `--to KEYS` | comma list of platform keys, or `all` / `working` (required) |
| `--text TEXT` / `--text-file PATH` | the body |
| `--media PATH` | image/video, repeatable |
| `--link URL` | URL to attach |
| `--title TITLE` | headline (Reddit/LinkedIn article/YouTube) |
| `--tag TAG` | hashtag without `#`, repeatable |
| `--dry-run` | validate + show intent; managers must not post |
| `--timeout N` | per-platform seconds (default 180) |
| `--json` | machine-readable results |

### Python surface
```python
from social_publisher import (
    Post, PostResult,          # the wire contract (model.py)
    fan_out, post_one,         # concurrent / single dispatch (publish.py)
    PLATFORMS, resolve,        # the catalog (registry.py)
    all_keys, working_keys,
    add_post_args, run_post,   # glue managers reuse (contract.py)
)
```

- **`Post(text, media, link, title, tags, overrides)`** — `overrides` is `{platform: text}` so
  one logical post becomes platform-native copy. `post.text_for(key)` resolves it.
- **`PostResult(platform, ok, id, url, error, skipped)`** — what a manager returns. Helpers:
  `ok_result(...)`, `fail(...)`, `skip(...)`.
- **`fan_out(post, platforms, dry_run=False, timeout=180)`** → `list[PostResult]`, order
  preserved, never raises. One thread + one subprocess per platform.

---

## 3. The manager contract (read this to add a platform)

`social_publisher` dispatches to a platform by shelling out to its manager CLI:

```
python3 -m <module> post --json --text "…" [--media P]… [--link U] [--title T] [--tag G]… [--dry-run]
```

The manager **must** print exactly one `PostResult` JSON object as the last stdout line:
```json
{"platform":"bluesky","ok":true,"id":"3k…","url":"https://bsky.app/…","error":null,"skipped":false}
```

Rules:
1. **Last stdout line is the result.** Logs/progress go to stderr (or earlier lines).
2. **`--dry-run` never touches the network** — validate and return `PostResult.skip(...)` or an
   `ok` result describing intent.
3. **No creds → `skip`, not crash.** If the platform isn't configured, return
   `PostResult.skip(platform, "no <TOKEN> configured")`. The orchestrator reports it distinctly.
4. **Never traceback.** Wrap your work so any error becomes `PostResult.fail(platform, msg)`.

The easy way to satisfy all four — reuse the glue:
```python
from social_publisher.contract import add_post_args, run_post

def _do_post(post, dry_run):       # the ONLY platform-specific part
    if dry_run:
        return PostResult.skip("bluesky", "dry-run")
    ...                            # call the API
    return PostResult.ok_result("bluesky", post_id, url)

# in build_parser():
sp = sub.add_parser("post"); add_post_args(sp)
sp.set_defaults(func=lambda a: run_post("bluesky", a, _do_post))
```
`run_post` does arg→Post, dry-run/JSON emission, exit codes, and exception→failure for you.

Then add a row to `registry.PLATFORMS` with the key, module, limits, and `status`.

---

## 4. Architecture

```
social_publisher/
├── __init__.py    re-export surface
├── model.py       Post + PostResult dataclasses (the wire contract) — no deps
├── registry.py    PLATFORMS catalog: key → module + capabilities + status
├── publish.py     fan_out / post_one — concurrent subprocess dispatch
├── contract.py    add_post_args / run_post — glue managers reuse
└── __main__.py    CLI (platforms, post)
```

**Why subprocess, not in-process imports?** It mirrors the toolkit idiom (edit_suite drives
`python3 -m youtube_publisher`), isolates each platform's heavy/optional deps (a Bluesky post
never imports the Meta SDK), and lets a hung platform be timed out and killed without taking the
orchestrator with it. The price — process spawn per platform — is negligible against network
latency, and the fan-out is concurrent anyway.

**Dependency direction:** managers depend on `social_publisher` (for the model + contract
glue); `social_publisher` depends on no manager (only names them by string in the registry).
No cycles. The registry is the single place that knows the platform set.

---

## 5. Next steps

1. **Per-platform managers** — `bluesky_manager`, `mastodon_manager`, `reddit_manager` (working
   today); `linkedin_manager`, `meta_manager`, `x_manager`, `tiktok_manager`, `rumble_manager`
   (gated). Each is a sibling; see its README.
2. **Scheduling** lives in `marketing_manager`, not here — this package is "post now,
   everywhere." Don't add a scheduler or a database.
3. **Result persistence** — `marketing_manager` logs results (campaign history); keep
   `social_publisher` stateless.
4. **Threaded posts / replies** — a future `--reply-to` map if a campaign needs threads; design
   it as an optional Post field, not a new package, when a real use case appears.
