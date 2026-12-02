import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import DialogEntry


@dataclass
class PlanRules:
    manual_exclusions: set[int] = field(default_factory=set)
    keep_foldered: bool = True
    keep_pinned: bool = True
    keep_privileged: bool = True
    keep_archived: bool = False
    keep_keywords: list[str] = field(default_factory=list)


def parse_number_tokens(text: str) -> set[int]:
    result: set[int] = set()
    for token in text.replace(",", " ").split():
        token = token.strip()
        if not token or token.startswith("#"):
            continue
        if "-" in token:
            left, right = token.split("-", 1)
            if left.isdigit() and right.isdigit():
                start, end = sorted((int(left), int(right)))
                result.update(range(start, end + 1))
                continue
        result.add(int(token))
    return result


def load_number_file(path: Path) -> set[int]:
    result: set[int] = set()
    if not path.exists():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0]
        if line.strip():
            result.update(parse_number_tokens(line))
    return result


def normalized_keywords(values: list[str]) -> list[str]:
    result = []
    for value in values:
        for part in value.split(","):
            part = part.strip().lower()
            if part:
                result.append(part)
    return result


def reasons_for_entry(entry: DialogEntry, rules: PlanRules) -> list[str]:
    reasons: list[str] = []
    if entry.is_left:
        reasons.append("already left")
    if entry.index in rules.manual_exclusions:
        reasons.append("manual exclusion")
    if rules.keep_foldered and entry.folder_names:
        reasons.append("in custom folder")
    if rules.keep_pinned and entry.is_pinned:
        reasons.append("pinned")
    if rules.keep_privileged and entry.is_creator:
        reasons.append("you are the owner")
    if rules.keep_privileged and entry.is_admin:
        reasons.append("you are an admin")
    if rules.keep_archived and entry.is_archived:
        reasons.append("archived")
    title = entry.title.lower()
    for keyword in normalized_keywords(rules.keep_keywords):
        if keyword in title:
            reasons.append(f"keyword: {keyword}")
    return reasons


def build_plan(entries: list[DialogEntry], rules: PlanRules) -> list[dict[str, Any]]:
    invalid = sorted(index for index in rules.manual_exclusions if index < 1 or index > len(entries))
    if invalid:
        raise ValueError(f"Manual exclusion indexes outside the scan range: {invalid}")

    planned = []
    for entry in entries:
        reasons = reasons_for_entry(entry, rules)
        data = entry.to_dict()
        data["decision"] = "keep" if reasons else "leave"
        data["reasons"] = reasons
        planned.append(data)
    return planned


def summarize_plan(planned: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(planned),
        "keep": sum(item["decision"] == "keep" for item in planned),
        "leave": sum(item["decision"] == "leave" for item in planned),
        "leave_channels": sum(item["decision"] == "leave" and item["kind"] == "channel" for item in planned),
        "leave_supergroups": sum(item["decision"] == "leave" and item["kind"] == "supergroup" for item in planned),
        "leave_groups": sum(item["decision"] == "leave" and item["kind"] == "group" for item in planned),
    }


def describe_planned(item: dict[str, Any], include_reasons: bool = False) -> str:
    username = f" @{item['username']}" if item.get("username") else ""
    folders = f" | folders: {';'.join(item.get('folder_names') or [])}" if item.get("folder_names") else ""
    reasons = f" | reasons: {'; '.join(item.get('reasons') or [])}" if include_reasons and item.get("reasons") else ""
    return (
        f"{item['index']}. [{item['kind']}] {item['title']}{username} | "
        f"activity: {item.get('last_message_date_local') or 'no data'}{folders}{reasons}"
    )


def write_plan(planned: list[dict[str, Any]], output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = output_dir / f"plan_{stamp}.json"
    keep_path = output_dir / f"plan_keep_{stamp}.txt"
    leave_path = output_dir / f"plan_leave_{stamp}.txt"

    payload = {
        "created_at": datetime.now().isoformat(),
        "summary": summarize_plan(planned),
        "entries": planned,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    keep_path.write_text(
        "\n".join(describe_planned(item, include_reasons=True) for item in planned if item["decision"] == "keep") + "\n",
        encoding="utf-8",
    )
    leave_path.write_text(
        "\n".join(describe_planned(item) for item in planned if item["decision"] == "leave") + "\n",
        encoding="utf-8",
    )

    latest = output_dir / "plan_latest.json"
    latest.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    latest_keep = output_dir / "plan_keep_latest.txt"
    latest_keep.write_text(keep_path.read_text(encoding="utf-8"), encoding="utf-8")
    latest_leave = output_dir / "plan_leave_latest.txt"
    latest_leave.write_text(leave_path.read_text(encoding="utf-8"), encoding="utf-8")
    return {
        "json": json_path,
        "keep": keep_path,
        "leave": leave_path,
        "latest_json": latest,
        "latest_keep": latest_keep,
        "latest_leave": latest_leave,
    }


def load_plan(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("entries", []))
