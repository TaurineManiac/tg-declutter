from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DialogEntry:
    index: int
    kind: str
    title: str
    username: str = ""
    entity_id: str = ""
    marked_id: int = 0
    peer_type: str = ""
    last_message_date_utc: str = ""
    last_message_date_local: str = ""
    participants_count: str = ""
    is_creator: bool = False
    is_admin: bool = False
    is_archived: bool = False
    is_pinned: bool = False
    is_left: bool = False
    unread_count: int = 0
    folder_ids: list[str] = field(default_factory=list)
    folder_names: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.peer_type}:{self.entity_id}"

    @property
    def kind_label(self) -> str:
        return {
            "channel": "channel",
            "supergroup": "supergroup",
            "group": "group",
        }.get(self.kind, self.kind)

    def describe(self) -> str:
        username = f" @{self.username}" if self.username else ""
        folders = f" | folders: {';'.join(self.folder_names)}" if self.folder_names else ""
        return (
            f"{self.index}. [{self.kind_label}] {self.title}{username} | "
            f"activity: {self.last_message_date_local or 'no data'}{folders}"
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DialogEntry:
        values = dict(data)
        values["folder_ids"] = list(values.get("folder_ids") or [])
        values["folder_names"] = list(values.get("folder_names") or [])
        for name in ("is_creator", "is_admin", "is_archived", "is_pinned", "is_left"):
            values[name] = bool(values.get(name, False))
        values["index"] = int(values.get("index", 0))
        values["marked_id"] = int(values.get("marked_id", 0))
        values["unread_count"] = int(values.get("unread_count", 0))
        return cls(**values)
