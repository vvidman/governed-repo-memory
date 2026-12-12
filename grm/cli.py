"""Command line interface: `python -m grm <command>`."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .config import ConfigError, get_value, load_config
from .documents import load_all
from .index import build_indexes, write_indexes
from .lifecycle import active_instructions, invalidation_report, overdue_entries, propose_invalidation
from .validate import Report, validate_tree


def _today(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def _print_report(report: Report) -> int:
    for w in report.warnings:
        print(f"warning: {w}")
    for e in report.errors:
        print(f"error: {e}", file=sys.stderr)
    if report.ok:
        print(f"OK ({len(report.warnings)} warning(s))")
        return 0
    print(f"FAILED: {len(report.errors)} error(s), {len(report.warnings)} warning(s)", file=sys.stderr)
    return 1


def cmd_validate(args, config) -> int:
    report = validate_tree(config)
    if args.binding == "github":
        from .bindings.github import check_codeowners

        report.extend(check_codeowners(config))
    if args.base:
        from .bindings.git import GitError, check_change_control

        try:
            report.extend(check_change_control(config, args.base, args.head))
        except GitError as exc:
            report.errors.append(str(exc))
    return _print_report(report)


def cmd_index(args, config) -> int:
    documents = load_all(config)
    broken = [d for d in documents if d.errors]
    for d in broken:
        print(f"skipped (invalid front matter): {d.rel_path}", file=sys.stderr)
    changed = write_indexes(build_indexes(config, documents))
    for path in changed:
        print(f"updated {path.relative_to(config.repo_root).as_posix()}")
    if not changed:
        print("indexes up to date")
    return 1 if broken else 0


def cmd_instructions(args, config) -> int:
    today = _today(args.today)
    active = active_instructions(config, load_all(config), today)
    if args.json:
        print(json.dumps(
            [
                {
                    "path": a.doc.rel_path,
                    "title": a.doc.meta.get("title"),
                    "category": a.doc.dir_category,
                    "priority": a.priority,
                    "uncertain": a.uncertain,
                }
                for a in active
            ],
            indent=2,
        ))
        return 0
    for a in active:
        flag = "  [UNCERTAIN: reconfirmation overdue]" if a.uncertain else ""
        print(f"{a.priority}  {a.doc.rel_path}  {a.doc.meta.get('title')}{flag}")
    return 0


def cmd_reconfirm(args, config) -> int:
    today = _today(args.today)
    overdue = overdue_entries(config, load_all(config), today)
    if args.report:
        Path(args.report).write_text(invalidation_report(config, overdue, today), encoding="utf-8")
    if args.apply and overdue:
        propose_invalidation(overdue, today)
        write_indexes(build_indexes(config, load_all(config)))
    for doc in overdue:
        print(doc.rel_path)
    if not overdue:
        print("nothing to reconfirm", file=sys.stderr)
    return 0


def cmd_config_get(args, config) -> int:
    try:
        value = get_value(config, args.key)
    except KeyError:
        print(f"unknown key: {args.key}", file=sys.stderr)
        return 2
    print(value if isinstance(value, (str, int)) else json.dumps(value))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="grm", description="Governed repo memory tooling")
    parser.add_argument("--repo", default=".", help="repository root (default: current folder)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate", help="check schema, indexes and (optionally) a change range")
    p.add_argument("--base", help="base revision of the proposed change (enables gate checks)")
    p.add_argument("--head", default="HEAD", help="head revision (default: HEAD)")
    p.add_argument("--binding", choices=["none", "github"], default="none",
                   help="also run the static checks of a reference binding")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("index", help="regenerate index.yaml files from front matter")
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("instructions", help="list entries a reader may take as instructions")
    p.add_argument("--today", help="evaluate at this date (YYYY-MM-DD)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_instructions)

    p = sub.add_parser("reconfirm", help="find overdue normative entries; propose invalidation")
    p.add_argument("--today", help="evaluate at this date (YYYY-MM-DD)")
    p.add_argument("--apply", action="store_true", help="write invalid_from into overdue entries")
    p.add_argument("--report", help="write a Markdown summary for the proposal to this file")
    p.set_defaults(func=cmd_reconfirm)

    p = sub.add_parser("config-get", help="print a configuration value, e.g. defaults.proposal_expiry_days")
    p.add_argument("key")
    p.set_defaults(func=cmd_config_get)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(Path(args.repo).resolve())
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return args.func(args, config)
