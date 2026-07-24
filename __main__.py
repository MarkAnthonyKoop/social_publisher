"""social_publisher CLI. `python3 -m social_publisher <subcommand>`.

    platforms                 list known platforms + capabilities
    post --to a,b,c --text …  broadcast a Post to several platforms at once

`post` is the headline command. `--to all` targets every known platform;
`--to working` targets only the free/working ones (good for a real dry-run-free
broadcast). Results print as a table, plus `--json` for machine consumers
(marketing_manager parses this).
"""
from __future__ import annotations

import argparse
import json
import sys

from .model import Post, PostResult
from .publish import fan_out
from .registry import PLATFORMS, all_keys, working_keys


def _expand_targets(raw: str) -> list[str]:
    raw = raw.strip().lower()
    if raw == "all":
        return all_keys()
    if raw == "working":
        return working_keys()
    return [t.strip() for t in raw.split(",") if t.strip()]


def _cmd_platforms(args: argparse.Namespace) -> int:
    if args.json:
        print(json.dumps([p.__dict__ for p in PLATFORMS], indent=2))
        return 0
    print(f"{'KEY':12} {'STATUS':8} {'CHARS':7} {'MEDIA':9} LABEL")
    for p in PLATFORMS:
        chars = "-" if p.max_chars is None else str(p.max_chars)
        print(f"{p.key:12} {p.status:8} {chars:7} {p.media:9} {p.label}")
    return 0


def _cmd_post(args: argparse.Namespace) -> int:
    text = args.text
    if args.text_file:
        text = open(args.text_file, encoding="utf-8").read()
    if text is None:
        print("error: provide --text or --text-file", file=sys.stderr)
        return 2

    post = Post(
        text=text,
        media=args.media or [],
        link=args.link,
        title=args.title,
        tags=args.tag or [],
    )
    targets = _expand_targets(args.to)
    results = fan_out(post, targets, dry_run=args.dry_run, timeout=args.timeout)

    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        _print_table(results)
    # Exit non-zero if any real failure (skips don't count).
    return 0 if all(r.ok for r in results) else 1


def _print_table(results: list[PostResult]) -> None:
    for r in results:
        if r.skipped:
            mark, detail = "skip", r.error or ""
        elif r.ok:
            mark, detail = " ok ", r.url or r.id or ""
        else:
            mark, detail = "FAIL", r.error or ""
        print(f"[{mark}] {r.platform:12} {detail}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="social_publisher")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("platforms", help="list known platforms")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=_cmd_platforms)

    sp = sub.add_parser("post", help="broadcast a post to several platforms")
    sp.add_argument("--to", required=True,
                    help="comma list of platform keys, or 'all' / 'working'")
    sp.add_argument("--text", default=None, help="post body")
    sp.add_argument("--text-file", default=None, help="read body from a file")
    sp.add_argument("--media", action="append", help="media path (repeatable)")
    sp.add_argument("--link", default=None)
    sp.add_argument("--title", default=None)
    sp.add_argument("--tag", action="append", help="hashtag without # (repeatable)")
    sp.add_argument("--dry-run", action="store_true",
                    help="validate + show intent; managers must not post")
    sp.add_argument("--timeout", type=int, default=180)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=_cmd_post)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
