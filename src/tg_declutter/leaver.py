import asyncio
import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from telethon import functions, types
from telethon.errors import FloodWaitError, RPCError

from .telegram_client import make_client


def item_key(item: dict[str, Any]) -> str:
    return f"{item.get('peer_type')}:{item.get('entity_id')}"


def entity_key(entity: Any) -> str | None:
    if isinstance(entity, types.Channel):
        return f"channel:{getattr(entity, 'id', '')}"
    if isinstance(entity, types.Chat):
        return f"chat:{getattr(entity, 'id', '')}"
    return None


def describe(item: dict[str, Any]) -> str:
    username = f" @{item.get('username')}" if item.get("username") else ""
    return f"{item.get('index')}. [{item.get('kind')}] {item.get('title')}{username}"


async def leave_entity(client, entity: Any) -> None:
    if isinstance(entity, types.Channel):
        await client(functions.channels.LeaveChannelRequest(entity))
        return
    if isinstance(entity, types.Chat):
        await client(functions.messages.DeleteChatUserRequest(entity.id, types.InputUserSelf()))
        return
    raise TypeError(f"Unsupported entity type: {type(entity)!r}")


def runtime_block_reason(item: dict[str, Any], allow_admin: bool, allow_created: bool) -> str:
    if item.get("is_creator") and not allow_created:
        return "owner protection"
    if item.get("is_admin") and not allow_admin:
        return "admin protection"
    return ""


async def leave_from_plan(
    home: Path,
    planned_entries: list[dict[str, Any]],
    output_dir: Path,
    *,
    execute: bool,
    confirm: str,
    max_actions: int,
    batch_size: int,
    delay: float,
    batch_pause: float,
    allow_admin: bool = False,
    allow_created: bool = False,
) -> dict[str, Any]:
    candidates = [item for item in planned_entries if item.get("decision") == "leave" and not item.get("is_left")]
    blocked = []
    selectable = []
    for item in candidates:
        reason = runtime_block_reason(item, allow_admin, allow_created)
        if reason:
            blocked.append({**item, "runtime_block_reason": reason})
        else:
            selectable.append(item)

    if max_actions > 0:
        selected = selectable[:max_actions]
    else:
        selected = selectable

    output_dir.mkdir(parents=True, exist_ok=True)
    preview_path = output_dir / "leave_execution_preview.txt"
    preview_path.write_text("\n".join(describe(item) for item in selected) + "\n", encoding="utf-8")

    if not execute:
        return {
            "dry_run": True,
            "candidates": len(candidates),
            "blocked": len(blocked),
            "selected": len(selected),
            "preview": str(preview_path),
        }
    if confirm != "LEAVE":
        raise RuntimeError("Real cleanup requires --execute --confirm LEAVE")

    client = make_client(home)
    await client.connect()
    stats = {"left": 0, "missing": 0, "errors": 0, "skipped_left": 0, "flood_wait": 0}
    log_path = output_dir / f"leave_actions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("No authorized session. Run `tg-declutter login` first.")

        wanted = {item_key(item): item for item in selected}
        live = {}
        async for dialog in client.iter_dialogs(archived=None):
            key = entity_key(dialog.entity)
            if key in wanted:
                live[key] = dialog.entity

        actions_in_batch = 0
        with log_path.open("a", encoding="utf-8") as log:
            for position, item in enumerate(selected, start=1):
                key = item_key(item)
                entity = live.get(key)
                if entity is None:
                    stats["missing"] += 1
                    log.write(json.dumps({"index": item.get("index"), "status": "missing"}, ensure_ascii=False) + "\n")
                    print(f"[{position}/{len(selected)}] Not found or already left: {describe(item)}")
                    continue

                if actions_in_batch >= batch_size:
                    print(f"Pausing between batches for {batch_pause} seconds...")
                    await asyncio.sleep(batch_pause)
                    actions_in_batch = 0

                try:
                    await leave_entity(client, entity)
                    stats["left"] += 1
                    actions_in_batch += 1
                    log.write(json.dumps({"index": item.get("index"), "status": "left"}, ensure_ascii=False) + "\n")
                    print(f"[{position}/{len(selected)}] Left: {describe(item)}")
                except FloodWaitError as exc:
                    stats["flood_wait"] += 1
                    log.write(
                        json.dumps({"index": item.get("index"), "status": "flood_wait", "seconds": exc.seconds}, ensure_ascii=False)
                        + "\n"
                    )
                    print(f"Telegram requested a FloodWait of {exc.seconds} seconds. Stopping.")
                    break
                except RPCError as exc:
                    stats["errors"] += 1
                    actions_in_batch += 1
                    error = f"{type(exc).__name__}: {exc}"
                    log.write(
                        json.dumps({"index": item.get("index"), "status": "error", "error": error}, ensure_ascii=False) + "\n"
                    )
                    print(f"[{position}/{len(selected)}] Error: {describe(item)} — {error}")

                if position < len(selected):
                    await asyncio.sleep(random.uniform(delay * 0.75, delay * 1.25))
    finally:
        await client.disconnect()

    return {
        "dry_run": False,
        "candidates": len(candidates),
        "blocked": len(blocked),
        "selected": len(selected),
        "stats": stats,
        "log": str(log_path),
    }
