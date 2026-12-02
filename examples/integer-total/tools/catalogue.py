"""Generate the overview from standards metadata; --check never edits it."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(data):
    if data["schema_version"] != 1:
        raise ValueError("unsupported catalogue schema")
    lines = ["# Starter standards", "", "Seven standards apply from the first commit. Their full rules are linked below.", "Human checks are named, never disguised as automated passes.", ""]
    seen = set()
    active = set()
    for entry in data["standards"]:
        if not re.fullmatch(r"STD-[0-9]{2,}", entry["id"]) or entry["id"] in seen or entry["level"] not in (1, 2, 3) or set(entry["applies_to"]) != {"software", "infrastructure", "docs"}:
            raise ValueError("invalid standard identity or applicability")
        seen.add(entry["id"])
        if entry.get("starter_status") not in {"active", "available"}:
            raise ValueError("invalid starter status")
        if entry["starter_status"] == "active":
            active.add(entry["id"])

        path = (ROOT / entry["path"]).resolve()
        if not path.is_relative_to((ROOT / "standards").resolve()) or not path.is_file():
            raise ValueError("standard document missing")
        body = path.read_text(encoding='utf-8')
        for value in (entry["id"], entry["title"], entry["level_1"], entry["later"], entry["evidence"]):
            if value not in body:
                raise ValueError("standard document differs from metadata: " + entry["id"])
        if f"Activation level: **{entry['level']}**." not in body:
            raise ValueError("standard activation level differs from metadata")
        if f"Starter status: **{entry['starter_status']}**." not in body:
            raise ValueError("standard starter status differs from metadata")
        for section in ("Purpose", "Levels", "Applies to", "How checked", "Opt out"):
            if f"## {section}" not in body:
                raise ValueError("standard section missing: " + entry["id"])
        lines.append(f"- [{entry['id']}: {entry['title']}](../../{entry['path']})")
    if not {"STD-01", "STD-03", "STD-15", "STD-28", "STD-32", "STD-33", "STD-34"}.issubset(active):
        raise ValueError("the seven owner-confirmed starter standards must stay active")
    available = data["available"]
    identities = [entry["id"] for entry in available]
    if len(identities) != len(set(identities)) or set(identities) & seen or set(identities) | seen != {f"STD-{i:02}" for i in range(1, 35)}:
        raise ValueError("available-standard inventory is incomplete or duplicated")
    lines.extend(["", "## Add when needed", "", "The remaining standards are listed below, without copying their documents.",
                  "Open the original mustertrol template checkout's `PLAYBOOK.md` for the full", "catalogue and `standards/` for the rules. Use the template version recorded in",
                  "`project.json`; ask the user for the source location if it is unavailable.",
                  "Activate a standard only by a user-accepted ADR. Maturity describes later", "evidence depth. An opt-out names scope, reason, owner role, compensating", "control and review date in an accepted ADR.", ""])
    lines.extend(f"- {entry['id']}: {entry['title']}" for entry in available)
    return "\n".join(lines) + "\n"



def main():
    output = render(json.loads((ROOT / "standards.json").read_text(encoding='utf-8')))
    target = ROOT / "docs/reference/standards.md"
    if sys.argv[1:] == ["--check"]:
        if not target.exists() or target.read_text(encoding='utf-8') != output:
            raise ValueError("starter overview drift: run python3 tools/catalogue.py")
        print("PASS: standards schema, document metadata and generated playbook")
    elif not sys.argv[1:]:
        target.write_text(output, encoding='utf-8')
    else:
        raise ValueError("usage: catalogue.py [--check]")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print("FAIL:", error)
        sys.exit(1)
