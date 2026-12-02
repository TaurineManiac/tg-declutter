import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from telethon import functions, types, utils

from .models import DialogEntry
from .telegram_client import make_client


def classify_entity(entity: Any) -> tuple[str | None, str | None]:
    if isinstance(entity, types.Channel):
        if getattr(entity, "megagroup", False):
            return "supergroup", "channel"
        return "channel", "channel"
    if isinstance(entity, types.Chat):
        return "group", "chat"
    return None, None


def format_dt(value: datetime | None, local: bool = False) -> str:
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    converted = value.astimezone() if local else value.astimezone(timezone.utc)
    return converted.strftime("%Y-%m-%d %H:%M:%S")


def filter_title(item: Any) -> str:
    title_obj = getattr(item, "title", None)
    return getattr(title_obj, "text", None) or str(title_obj or "unnamed")


def peer_ids(peers: list[Any] | None) -> set[int]:
    result: set[int] = set()
    for peer in peers or []:
        try:
            result.add(utils.get_peer_id(peer))
        except (TypeError, ValueError, AttributeError):
            continue
    return result


async def load_folder_definitions(client) -> list[dict[str, Any]]:
    response = await client(functions.messages.GetDialogFiltersRequest())
    raw_filters = getattr(response, "filters", response)
    folders = []
    for item in raw_filters:
        if isinstance(item, types.DialogFilterDefault):
            continue
        folders.append(
            {
                "id": str(getattr(item, "id", "")),
                "title": filter_title(item),
                "pinned_ids": peer_ids(getattr(item, "pinned_peers", [])),
                "include_ids": peer_ids(getattr(item, "include_peers", [])),
                "exclude_ids": peer_ids(getattr(item, "exclude_peers", [])),
                "groups": bool(getattr(item, "groups", False)),
                "broadcasts": bool(getattr(item, "broadcasts", False)),
                "exclude_archived": bool(getattr(item, "exclude_archived", False)),
            }
        )
    return folders


def folders_for_entry(entry: DialogEntry, folders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    matches = []
    for folder in folders:
        marked_id = entry.marked_id
        explicit = marked_id in folder["pinned_ids"] or marked_id in folder["include_ids"]
        class_based = False
        if folder["groups"] and entry.kind in {"group", "supergroup"}:
            class_based = True
        if folder["broadcasts"] and entry.kind == "channel":
            class_based = True
        excluded = marked_id in folder["exclude_ids"]
        if (explicit or class_based) and not excluded:
            matches.append(folder)
    return matches


def sort_key(entry: DialogEntry) -> datetime:
    if not entry.last_message_date_utc:
        return datetime.min.replace(tzinfo=timezone.utc)
    return datetime.strptime(entry.last_message_date_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def csv_ready(entry: DialogEntry) -> dict[str, Any]:
    data = entry.to_dict()
    data["folder_ids"] = ";".join(entry.folder_ids)
    data["folder_names"] = ";".join(entry.folder_names)
    return data


def write_scan_outputs(entries: list[DialogEntry], output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = output_dir / f"scan_{stamp}.json"
    csv_path = output_dir / f"scan_{stamp}.csv"
    txt_path = output_dir / f"scan_{stamp}.txt"

    payload = {
        "created_at": datetime.now().isoformat(),
        "entry_count": len(entries),
        "entries": [entry.to_dict() for entry in entries],
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    fieldnames = list(entries[0].to_dict().keys()) if entries else list(DialogEntry(0, "", "").to_dict().keys())
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_ready(entry) for entry in entries)

    txt_path.write_text("\n".join(entry.describe() for entry in entries) + "\n", encoding="utf-8")

    latest_json = output_dir / "scan_latest.json"
    latest_csv = output_dir / "scan_latest.csv"
    latest_txt = output_dir / "scan_latest.txt"
    latest_json.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    latest_csv.write_text(csv_path.read_text(encoding="utf-8-sig"), encoding="utf-8")
    latest_txt.write_text(txt_path.read_text(encoding="utf-8"), encoding="utf-8")
    return {
        "json": json_path,
        "csv": csv_path,
        "txt": txt_path,
        "latest_json": latest_json,
        "latest_csv": latest_csv,
        "latest_txt": latest_txt,
    }


async def scan_dialogs(home: Path) -> dict[str, Any]:
    client = make_client(home)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise RuntimeError("No authorized session. Run `tg-declutter login` first.")

        folders = await load_folder_definitions(client)
        entries: list[DialogEntry] = []
        skipped_users = 0
        skipped_unsupported = 0

        async for dialog in client.iter_dialogs(archived=None):
            entity = dialog.entity
            kind, peer_type = classify_entity(entity)
            if kind is None:
                if isinstance(entity, types.User):
                    skipped_users += 1
                else:
                    skipped_unsupported += 1
                continue

            entry = DialogEntry(
                index=0,
                kind=kind,
                title=" ".join(str(getattr(entity, "title", None) or dialog.title or "").split()),
                username=getattr(entity, "username", None) or "",
                entity_id=str(getattr(entity, "id", "")),
                marked_id=int(dialog.id),
                peer_type=peer_type,
                last_message_date_utc=format_dt(dialog.date),
                last_message_date_local=format_dt(dialog.date, local=True),
                participants_count=str(getattr(entity, "participants_count", "") or ""),
                is_creator=bool(getattr(entity, "creator", False)),
                is_admin=bool(getattr(entity, "admin_rights", None)),
                is_archived=bool(dialog.archived),
                is_pinned=bool(dialog.pinned),
                is_left=bool(getattr(entity, "left", False)),
                unread_count=int(dialog.unread_count or 0),
            )
            matches = folders_for_entry(entry, folders)
            entry.folder_ids = [folder["id"] for folder in matches]
            entry.folder_names = [folder["title"] for folder in matches]
            entries.append(entry)

        entries.sort(key=sort_key, reverse=True)
        for index, entry in enumerate(entries, start=1):
            entry.index = index

        paths = write_scan_outputs(entries, home / "exports")
        return {
            "entries": entries,
            "paths": paths,
            "counts": {
                "total": len(entries),
                "channels": sum(entry.kind == "channel" for entry in entries),
                "supergroups": sum(entry.kind == "supergroup" for entry in entries),
                "groups": sum(entry.kind == "group" for entry in entries),
                "skipped_users": skipped_users,
                "skipped_unsupported": skipped_unsupported,
                "in_custom_folders": sum(bool(entry.folder_names) for entry in entries),
            },
        }
    finally:
        await client.disconnect()


def load_scan(path: Path) -> list[DialogEntry]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [DialogEntry.from_dict(item) for item in payload.get("entries", [])]
