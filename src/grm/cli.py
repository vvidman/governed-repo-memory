"""Command line interface: `python -m grm <command>`."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .config import ConfigError, default_repo_root, get_value, load_config
from .documents import load_all
from .index import build_indexes, write_indexes
from .lifecycle import (
    active_instructions,
    approve,
    invalidation_report,
    overdue_entries,
    pending_approval,
    propose_invalidation,
)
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


def cmd_review(args, config) -> int:
    pending = pending_approval(config, load_all(config), args.category)
    if not pending:
        print("nothing awaits approval")
        return 0
    current = None
    for doc in pending:
        if doc.dir_category != current:
            current = doc.dir_category
            count = sum(1 for d in pending if d.dir_category == current)
            print(f"\n{current} ({count})")
        print(f"  {doc.rel_path}  [{doc.meta.get('provenance')}, {doc.meta.get('source')}]"
              f"  {doc.meta.get('title')}")
    print("\napprove in small batches, e.g. one category per pull request:"
          "\n  grm approve --category <name>   or   grm approve <path> ...")
    return 0


def cmd_approve(args, config) -> int:
    documents = load_all(config)
    pending = pending_approval(config, documents, args.category)
    if args.paths:
        wanted = {Path(p).resolve() for p in args.paths}
        unknown = wanted - {d.path.resolve() for d in pending}
        for path in sorted(unknown):
            print(f"error: not a proposed normative entry: {path}", file=sys.stderr)
        if unknown:
            return 1
        pending = [d for d in pending if d.path.resolve() in wanted]
    elif not args.category:
        print("error: name entries or pass --category", file=sys.stderr)
        return 2
    approve(pending)
    write_indexes(build_indexes(config, load_all(config)))
    for doc in pending:
        print(f"approved {doc.rel_path}")
    print(f"{len(pending)} entr{'y' if len(pending) == 1 else 'ies'} approved; "
          "commit as yourself and merge through review")
    return 0


def cmd_triage(args, config) -> int:
    from .triage import TriageError, agent_command, render_report, triage

    pending = pending_approval(config, load_all(config), args.category)
    if args.paths:
        wanted = {Path(p).resolve() for p in args.paths}
        pending = [d for d in pending if d.path.resolve() in wanted]
    if not pending:
        print("nothing awaits approval")
        return 0
    try:
        argv, timeout = agent_command(config, args.command)
        results = []
        for doc in pending:
            print(f"triaging {doc.rel_path} ...", file=sys.stderr)
            results.extend(triage(config, [doc], argv, timeout))
    except TriageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = render_report(results, argv, _today(args.today))
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
        print(f"report written to {args.report}")
    else:
        print(report)
    return 0


def cmd_config_get(args, config) -> int:
    try:
        value = get_value(config, args.key)
    except KeyError:
        print(f"unknown key: {args.key}", file=sys.stderr)
        return 2
    print(value if isinstance(value, (str, int)) else json.dumps(value))
    return 0


def cmd_init(args) -> int:
    from .init import apply_plan, build_plan

    repo = Path(args.repo).resolve() if args.repo else default_repo_root()
    plan = build_plan(
        repo, root=args.root, layout=args.layout, owners=args.owner,
        version=args.grm_version, default_branch=args.default_branch,
    )
    print(f"layout: {plan.layout}   memory folder: {plan.root}/")
    if not args.dry_run:
        apply_plan(repo, plan)
    for change in plan.changes:
        note = f"  ({change.note})" if change.note else ""
        print(f"{change.action:>10}  {change.path}{note}")
    if plan.mappings:
        print("\nstatus mapping (review these in the adoption pull request):")
        for line in plan.mappings:
            print(f"  {line}")
    if args.dry_run:
        print("\ndry run: nothing was written")
    else:
        print("\nnext: review the changes, set real code owners, enable the branch ruleset,"
              " then run `grm validate --binding github`")
    return 0


def build_parser() -> argparse.ArgumentParser:
    from .init import default_version

    parser = argparse.ArgumentParser(prog="grm", description="Governed repo memory tooling")
    parser.add_argument("--version", action="version", version=f"grm {__version__}")
    parser.add_argument("--repo", help="repository root (default: enclosing git work tree)")
    parser.add_argument("--root", help="memory folder relative to the repository root "
                                       "(default: the top-level folder holding memory.config.yaml)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="install governed memory into this repository")
    p.add_argument("--layout", choices=["auto", "fresh", "ckb"], default="auto",
                   help="auto detects a contributor-knowledge-base repository (docs/index.yaml)")
    p.add_argument("--owner", action="append", default=[],
                   help="code owner for protected paths, e.g. @alice or @org/team (repeatable)")
    p.add_argument("--grm-version", default=default_version(),
                   help="tag of governed-repo-memory the workflow pins (default: this version)")
    p.add_argument("--default-branch", default="main")
    p.add_argument("--dry-run", action="store_true", help="show the plan, write nothing")
    p.set_defaults(func=None)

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

    p = sub.add_parser("review", help="list normative entries awaiting human approval")
    p.add_argument("--category")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("approve", help="approve proposed normative entries (humans only)")
    p.add_argument("paths", nargs="*")
    p.add_argument("--category", help="approve every proposed entry of this category")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("triage", help="sort entries awaiting approval by evidence in the code "
                                      "(runs a configurable agent; never approves)")
    p.add_argument("paths", nargs="*", help="limit to these entries")
    p.add_argument("--category")
    p.add_argument("--command", help="agent command (prompt on stdin, JSON on stdout); "
                                     "overrides triage.command in the config")
    p.add_argument("--report", help="write the Markdown report to this file")
    p.add_argument("--today", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_triage)

    p = sub.add_parser("config-get", help="print a configuration value, e.g. defaults.proposal_expiry_days")
    p.add_argument("key")
    p.set_defaults(func=cmd_config_get)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            return cmd_init(args)
        repo = Path(args.repo).resolve() if args.repo else default_repo_root()
        config = load_config(repo, args.root)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return args.func(args, config)
