"""PRIV-001/002: only the privacy tools read external personal rules."""
import ipaddress
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path

from files import source_files
from privacy_rules import parse_rules, render_rules
from scanner import scan_files

ROOT = Path(__file__).resolve().parents[1]
BLANK_WARNING = ('WARNING: Personal data is not checked: the rules file is blank. '
                 'Run make privacy-init to add values.')


def pattern_path(root):
    configured = os.environ.get("PROJECT_PRIVACY_FILE")
    if configured:
        return Path(configured).expanduser()
    try:
        project = json.loads((root / "project.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        project = {}
    except (OSError, ValueError):
        raise ValueError("project.json must be a readable UTF-8 JSON object for the default privacy path") from None
    if not isinstance(project, dict):
        raise ValueError("project.json must contain a JSON object for the default privacy path")
    name = project.get("name", root.name)
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        source = "project.json name" if "name" in project else "checkout directory name"
        raise ValueError(f"{source} must be a string matching [A-Za-z0-9][A-Za-z0-9._-]* for the default privacy path")
    return Path.home() / ".config" / name / "personal-patterns.txt"


def validate_external(path, root):
    if not path.is_absolute():
        raise ValueError("privacy pattern path must be absolute")
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise ValueError("privacy pattern path must not use symlinks")
    resolved = path.resolve()
    if resolved == root or root in resolved.parents:
        raise ValueError("privacy pattern file must be outside every repository")
    for parent in resolved.parents:
        if (parent / ".git").exists() or (parent / "HEAD").is_file() and (parent / "objects").is_dir():
            raise ValueError("privacy pattern file must be outside every repository")
    # Also catches a worktree selected through environment configuration.
    existing = next(p for p in resolved.parents if p.exists())
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    probe = subprocess.run(["git", "-C", str(existing), "rev-parse", "--is-inside-work-tree"], capture_output=True, env=env)
    if probe.returncode == 0:
        raise ValueError("privacy pattern file must be outside every repository")
    return resolved


def site_values(text):
    # URLs reference upstream docs/packages rather than operational inventory.
    text = re.sub(r"https?://[^\s<>\)]+", "", text)
    for raw in re.findall(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])|(?<![\w:])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}(?![\w:])", text):
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError:
            continue
        docs = ["192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32"]
        if ip.is_loopback or ip.is_unspecified or any(ip in ipaddress.ip_network(net) for net in docs if ip.version == ipaddress.ip_network(net).version):
            continue
        return True
    if re.search(r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", text):
        return True
    if re.search(r"/home/" + r"(?!you(?:\b|/))[^\s/'\"<>]+", text):
        return True
    # Heuristic: dotted hostnames, excluding reserved examples and file suffixes.
    extensions = {"md", "py", "json", "yaml", "yml", "toml", "txt", "svg", "png", "sh", "lock", "jinja", "rules", "cfg", "html"}
    for host in re.findall(r"\b[a-zA-Z][a-zA-Z0-9-]*(?:\.[a-zA-Z][a-zA-Z0-9-]*)+\b", text):
        host = host.lower()
        if host == "example.com" or host.endswith(".example.com") or host == "home.arpa" or host.endswith(".home.arpa"):
            continue
        if host.rsplit(".", 1)[1] not in extensions and not re.search(r"[A-Z_]", host) and host.endswith((".internal", ".local", ".lan", ".net", ".org", ".com")):
            return True
    return False


def load_rules(path, root):
    path = validate_external(path, root)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        raise ValueError("tier 2 NOT RUN: external pattern file missing; run make privacy-init") from None
    with os.fdopen(fd, encoding='utf-8') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("privacy pattern file must be regular")
        if os.fstat(stream.fileno()).st_mode & 0o077:
            raise ValueError("tier 2 NOT RUN: personal rules must have owner-only permissions")
        try:
            rules = parse_rules(stream.read())
        except UnicodeError:
            raise ValueError('tier 2 NOT RUN: personal rules must be UTF-8') from None
    if not rules:
        print(BLANK_WARNING)
    return render_rules(rules)


def scan(root, path, files, config):
    if config.get("visibility") not in {"public", "private"}:
        raise ValueError("visibility must be public or private; refusing to weaken privacy")
    personal_config = load_rules(path, root)
    failures = []
    # Preflight first, then upstream secrets and isolated personal rules, in order.
    for rules in (None, personal_config):
        try:
            scan_files(root, files, personal_config=rules)
        except ValueError as error:
            failures.append(str(error))
    tier3(root, files, config)
    if failures:
        raise ValueError('; '.join(failures))
    print("PASS: privacy tiers 1, 2 and 3 (heuristic coverage; not proof of absence)")


MEDIA_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff", ".heic",
                  ".pdf", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}


def tier3_designated(root, config):
    designated = config.get("tier3_files")
    if designated is None:  # missing or explicit null
        designated = []
    if not isinstance(designated, list) or not all(isinstance(name, str) for name in designated):
        raise ValueError("tier3_files must be a list of exact paths")
    if designated:
        adr = config.get("tier3_adr")
        if not adr or not (root / adr).is_file():
            raise ValueError("tier-3 files need an ADR")
        adr_path = (root / adr).resolve()
        if not adr_path.is_relative_to(root.resolve()):
            raise ValueError("tier-3 ADR must be inside the repository")
        record = adr_path.read_text(encoding='utf-8')
        if "Status: Accepted" not in record:
            raise ValueError("tier-3 exemption requires an accepted repository ADR")
        for name in designated:
            if Path(name).is_absolute() or ".." in Path(name).parts or any(c in name for c in "*?[") or f"`{name}`" not in record:
                raise ValueError("tier-3 file must be an exact path named in the ADR")
    return designated


def shown(name):
    """A file name safe to print on one line: controls, invisible format
    characters (such as right-to-left overrides), line separators and
    undecodable bytes are escaped. Never use the result as a file argument."""
    text = name.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")
    return "".join(f"\\u{ord(c):04x}" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c
                   for c in text)


def media_hint(name, data):
    """Binary media often carries the value in metadata, e.g. Inkscape's PNG note."""
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf" or data.startswith(b"%PDF-"):
        return ("Fix: the value may be in the PDF's metadata; export a clean copy "
                "from your PDF program")
    if suffix == ".gif":
        return "Fix: the value may be in the GIF comment; remove the comment in your editor"
    if suffix in {".tif", ".tiff", ".heic"}:
        return "Fix: the value may be in the file's metadata; convert it to a clean PNG or JPEG"
    if suffix in MEDIA_SUFFIXES:
        target = (f"FILE={shlex.quote(name)}" if shown(name) == name
                  else "FILE=<new name> after renaming the file to plain characters")
        return ("Fix: the value may be in the file's metadata (Inkscape PNGs carry "
                f"a software note); clean it with make strip-metadata {target}")
    if b"\0" in data[:8000]:
        return ("Fix: the value is inside this binary file; remove it at the source "
                "and do not commit build output")
    return None


def tier3_flagged(entries, designated, config, source=None, on_hit=None):
    """Print one redacted line per hit; return the entries that fail the gate.

    Entries are (name, data, ...) tuples. Hits are returned without their data,
    as (name, ...), so a large push does not keep flagged contents in memory.
    on_hit(entry) runs right after each finding's lines, for extra remedies.
    Anything but an explicit private visibility is treated as public.
    """
    public = config.get("visibility") != "private"
    failed = []
    for entry in entries:
        name, data = entry[0], entry[1]
        if name in designated or not site_values(data.decode("utf-8", errors="ignore")):
            continue
        label = f" [{source}]" if source else ""
        print(f"{'FAIL' if public else 'WARNING'} tier 3: {shown(name)} (value redacted){label}")
        # A pushed version is fixed by a rewrite, not by cleaning today's file.
        hint = None if source else media_hint(name, data)
        if hint:
            print(hint)
        if on_hit:
            on_hit(entry)
        if public:
            failed.append((name, *entry[2:]))
    return failed


def tier3(root, files, config):
    designated = tier3_designated(root, config)
    entries = ((path.relative_to(root).as_posix(), path.read_bytes()) for path in files)
    failures = len(tier3_flagged(entries, designated, config))
    if failures:
        raise ValueError(f"privacy gate failed: {failures} finding(s)")
    print("PASS: privacy tier 3 (heuristic coverage; not proof of absence)")


if __name__ == "__main__":
    try:
        if sys.argv[1:]:
            raise ValueError('use make privacy-init for the user-run helper')
        scan(ROOT, pattern_path(ROOT), source_files(ROOT), json.loads((ROOT / "project.json").read_text(encoding='utf-8')))
    except (ValueError, OSError) as error:
        # Do not print exception paths/values from a pattern-file read failure.
        print(str(error) if isinstance(error, ValueError) else "FAIL: privacy file unavailable or unreadable")
        sys.exit(1)
