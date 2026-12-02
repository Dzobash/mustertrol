"""Generate the overview from standards metadata; --check never edits it.

The mode comes from the entry point, never from the metadata: the template
source renders `PLAYBOOK.md` with `--playbook`, and every other checkout renders
its starter overview. A copy that carries the full catalogue therefore cannot
check `PLAYBOOK.md` in place of its own overview.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The seven standards every generated repository activates.
STARTERS = {"STD-01", "STD-03", "STD-15", "STD-28", "STD-32", "STD-33", "STD-34"}

PLAYBOOK_HEADER = [
    "# Standards playbook", "",
    "Generated from `standards.json`; edit metadata and standard documents together.",
    "", "```text", "standard outcome --> optional patterns --> owner ADR --> repository evidence", "```",
    "", "Levels: 1 at first commit; 2 before release/deploy; 3 before others rely on it.",
    "Seven starter standards are active; all others are available, activated only by user ADR.",
    "Human checks are named, never disguised as automated passes.", "",
]
STARTER_HEADER = [
    "# Starter standards", "",
    "Seven standards apply from the first commit. Their full rules are linked below.",
    "Human checks are named, never disguised as automated passes.", "",
]
STARTER_INVENTORY = [
    "", "## Add when needed", "",
    "The remaining standards are listed below, without copying their documents.",
    "Open the original mustertrol template checkout's `PLAYBOOK.md` for the full",
    "catalogue and `standards/` for the rules. Use the template version recorded in",
    "`project.json`; ask the user for the source location if it is unavailable.",
    "Activate a standard only by a user-accepted ADR. Maturity describes later",
    "evidence depth. An opt-out names scope, reason, owner role, compensating",
    "control and review date in an accepted ADR.", "",
]


def render(data, *, playbook=False):
    """Render the full playbook for the template source, else the starter overview."""
    if data["schema_version"] != 1:
        raise ValueError("unsupported catalogue schema")
    # The template source keeps all 34 standards; consumers get the seven
    # active ones plus a name-and-title inventory of the rest.
    available = None if playbook else data.get("available")
    if not playbook and not isinstance(available, list):
        raise ValueError("available-standard inventory must be a list")
    if playbook and "available" in data:
        raise ValueError("the template source catalogue keeps every standard; "
                         "drop the available inventory")
    lines = list(PLAYBOOK_HEADER if playbook else STARTER_HEADER)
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
        if not playbook:
            lines.append(f"- [{entry['id']}: {entry['title']}](../../{entry['path']})")
        else:
            lines.extend([f"## [{entry['id']}: {entry['title']}]({entry['path']})", "", f"Starter status: **{entry['starter_status']}**.", "", f"Activation level: **{entry['level']}**.", "", entry["level_1"], "", entry["later"], "", "**Evidence:** " + entry["evidence"], ""])
    if playbook and not {f"STD-{i:02}" for i in range(1, 32)}.issubset(seen):
        raise ValueError("catalogue must preserve the 26 owner standards and 5 process/module standards; additions are allowed")
    if not STARTERS.issubset(active):
        raise ValueError("the seven owner-confirmed starter standards must stay active")
    if playbook:
        return "\n".join(lines)
    identities = [entry["id"] for entry in available]
    if len(identities) != len(set(identities)) or set(identities) & seen or set(identities) | seen != {f"STD-{i:02}" for i in range(1, 35)}:
        raise ValueError("available-standard inventory is incomplete or duplicated")
    lines.extend(STARTER_INVENTORY)
    lines.extend(f"- {entry['id']}: {entry['title']}" for entry in available)
    return "\n".join(lines) + "\n"


def target(root, *, playbook=False):
    """The generated file the chosen mode owns; never a silent guess."""
    return root / ("PLAYBOOK.md" if playbook else "docs/reference/standards.md")


def main():
    args = sys.argv[1:]
    playbook = "--playbook" in args
    if any(arg not in ("--check", "--playbook") for arg in args) or len(set(args)) != len(args):
        raise ValueError("usage: catalogue.py [--check] [--playbook]")
    data = json.loads((ROOT / "standards.json").read_text(encoding='utf-8'))
    output = render(data, playbook=playbook)
    generated = target(ROOT, playbook=playbook)
    label = "PLAYBOOK" if playbook else "starter overview"
    if "--check" in args:
        if not generated.exists() or generated.read_text(encoding='utf-8') != output:
            raise ValueError(label + " drift: run python3 tools/catalogue.py"
                             + (" --playbook" if playbook else ""))
        print("PASS: standards schema, document metadata and generated playbook")
    else:
        generated.write_text(output, encoding='utf-8')


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print("FAIL:", error)
        sys.exit(1)
