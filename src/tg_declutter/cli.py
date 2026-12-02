import argparse
import asyncio
import sys
from pathlib import Path

from . import __version__
from .auth import login, logout
from .config import ConfigError, ensure_home, resolve_home, write_env_template
from .leaver import leave_from_plan
from .planner import PlanRules, build_plan, load_number_file, load_plan, parse_number_tokens, summarize_plan, write_plan
from .scanner import load_scan, scan_dialogs


def default_exports(home: Path) -> Path:
    return home / "exports"


def add_home_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--home", default=None, help="Directory for config, session and exports (default: ~/.tg-declutter)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tg-declutter",
        description="Local Telegram channel/chat decluttering tool with safe preview and controlled cleanup.",
    )
    parser.add_argument("--version", action="version", version=f"tg-declutter {__version__}")
    add_home_argument(parser)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-config", help="Create a local .env template for Telegram API credentials")
    subparsers.add_parser("login", help="Sign in with a Telegram QR code")
    subparsers.add_parser("logout", help="Log out and remove local session files")
    subparsers.add_parser("scan", help="Scan channels/groups without changing anything")

    plan_parser = subparsers.add_parser("plan", help="Build a keep/leave plan from a scan")
    plan_parser.add_argument("--scan", default=None, help="Scan JSON file (default: exports/scan_latest.json)")
    plan_parser.add_argument("--exclude", default="", help="Manual exclusion numbers or ranges, e.g. '1,4-8,15'")
    plan_parser.add_argument("--exclude-file", default="", help="File with manual exclusion numbers")
    plan_parser.add_argument("--keep-keyword", action="append", default=[], help="Keep groups/channels containing this keyword in the title")
    plan_parser.add_argument("--no-keep-folders", action="store_true", help="Do not automatically keep items in custom Telegram folders")
    plan_parser.add_argument("--no-keep-pinned", action="store_true", help="Do not automatically keep pinned chats")
    plan_parser.add_argument("--keep-archived", action="store_true", help="Automatically keep archived chats")
    plan_parser.add_argument("--allow-privileged-cleanup", action="store_true", help="Allow owner/admin chats to become cleanup candidates")

    leave_parser = subparsers.add_parser("leave", help="Preview or execute controlled leaving from a plan")
    leave_parser.add_argument("--plan", default=None, help="Plan JSON file (default: exports/plan_latest.json)")
    leave_parser.add_argument("--execute", action="store_true", help="Actually leave; without this only a dry-run is shown")
    leave_parser.add_argument("--confirm", default="", help="Must be exactly LEAVE when --execute is used")
    leave_parser.add_argument("--max-actions", type=int, default=20, help="Maximum leave actions in this run; 0 means no limit")
    leave_parser.add_argument("--batch-size", type=int, default=20)
    leave_parser.add_argument("--delay", type=float, default=5.0)
    leave_parser.add_argument("--batch-pause", type=float, default=30.0)
    leave_parser.add_argument("--allow-admin", action="store_true", help="Allow leaving chats where you are an admin")
    leave_parser.add_argument("--allow-created", action="store_true", help="Allow leaving chats you created")

    return parser


async def run_async(args: argparse.Namespace) -> int:
    home = ensure_home(resolve_home(args.home))

    if args.command == "init-config":
        path = write_env_template(home)
        print(f"Created or found config template: {path}")
        print("Fill TELEGRAM_API_ID and TELEGRAM_API_HASH locally. Do not share them.")
        return 0

    if args.command == "login":
        return await login(home)

    if args.command == "logout":
        return await logout(home)

    if args.command == "scan":
        result = await scan_dialogs(home)
        counts = result["counts"]
        print(f"Scanned: {counts['total']}")
        print(
            f"Channels: {counts['channels']}; supergroups: {counts['supergroups']}; "
            f"groups: {counts['groups']}; in custom folders: {counts['in_custom_folders']}"
        )
        print(f"JSON: {result['paths']['latest_json']}")
        print(f"Text list: {result['paths']['latest_txt']}")
        return 0

    if args.command == "plan":
        scan_path = Path(args.scan) if args.scan else default_exports(home) / "scan_latest.json"
        entries = load_scan(scan_path)
        manual = parse_number_tokens(args.exclude) if args.exclude else set()
        if args.exclude_file:
            manual.update(load_number_file(Path(args.exclude_file)))
        rules = PlanRules(
            manual_exclusions=manual,
            keep_foldered=not args.no_keep_folders,
            keep_pinned=not args.no_keep_pinned,
            keep_privileged=not args.allow_privileged_cleanup,
            keep_archived=args.keep_archived,
            keep_keywords=args.keep_keyword,
        )
        planned = build_plan(entries, rules)
        paths = write_plan(planned, default_exports(home))
        summary = summarize_plan(planned)
        print(
            f"Plan built. Total: {summary['total']}; keep: {summary['keep']}; "
            f"leave candidates: {summary['leave']}"
        )
        print(
            f"Leave breakdown: channels={summary['leave_channels']}; "
            f"supergroups={summary['leave_supergroups']}; groups={summary['leave_groups']}"
        )
        print(f"Keep list: {paths['latest_keep']}")
        print(f"Leave list: {paths['latest_leave']}")
        print(f"Plan JSON: {paths['latest_json']}")
        return 0

    if args.command == "leave":
        plan_path = Path(args.plan) if args.plan else default_exports(home) / "plan_latest.json"
        planned = load_plan(plan_path)
        result = await leave_from_plan(
            home,
            planned,
            default_exports(home),
            execute=args.execute,
            confirm=args.confirm,
            max_actions=args.max_actions,
            batch_size=args.batch_size,
            delay=args.delay,
            batch_pause=args.batch_pause,
            allow_admin=args.allow_admin,
            allow_created=args.allow_created,
        )
        if result.get("dry_run"):
            print(
                f"Dry-run only. Candidates: {result['candidates']}; blocked by runtime protections: {result['blocked']}; "
                f"selected for this run: {result['selected']}"
            )
            print(f"Preview: {result['preview']}")
            print("Nothing was changed. Use --execute --confirm LEAVE to perform cleanup.")
        else:
            stats = result["stats"]
            print(
                f"Done. left={stats['left']}; missing={stats['missing']}; errors={stats['errors']}; "
                f"flood_wait={stats['flood_wait']}"
            )
            print(f"Log: {result['log']}")
        return 0

    raise RuntimeError(f"Unknown command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return asyncio.run(run_async(args))
    except (ConfigError, RuntimeError, ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
