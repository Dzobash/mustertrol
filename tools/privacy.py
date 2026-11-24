"""PRIV-001/002: only the privacy tools read external personal rules."""
import ipaddress
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

from files import source_files
from privacy_rules import parse_rules, render_rules
from scanner import scan_files

ROOT = Path(__file__).resolve().parents[1]


def pattern_path():
    configured = os.environ.get("PROJECT_PRIVACY_FILE") or os.environ.get("MUSTERTROL_PRIVACY_FILE")
    return Path(configured).expanduser() if configured else Path.home() / ".config/mustertrol/personal-patterns.txt"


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


def initialize(path, root):
    path = validate_external(path, root)
    starter = (ROOT / "tools/privacy-patterns.txt").read_text()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        print("Privacy pattern file already exists; left unchanged and unread.")
        return
    with os.fdopen(fd, "w") as stream:
        stream.write(starter)
    print("Created commented external starter. WARNING: the user must add patterns; unfilled catches nothing.")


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
    with os.fdopen(fd) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("privacy pattern file must be regular")
        if os.fstat(stream.fileno()).st_mode & 0o077:
            raise ValueError("tier 2 NOT RUN: personal rules must have owner-only permissions")
        try:
            rules = parse_rules(stream.read())
        except UnicodeError:
            raise ValueError('tier 2 NOT RUN: personal rules must be UTF-8') from None
    if not rules:
        print("WARNING: tier-2 file is empty; no personal identifiers can be detected.")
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


def tier3(root, files, config):
    designated = config.get("tier3_files", [])
    if designated:
        adr = config.get("tier3_adr")
        if not adr or not (root / adr).is_file():
            raise ValueError("tier-3 files need an ADR")
        adr_path = (root / adr).resolve()
        if not adr_path.is_relative_to(root.resolve()):
            raise ValueError("tier-3 ADR must be inside the repository")
        record = adr_path.read_text()
        if "Status: Accepted" not in record:
            raise ValueError("tier-3 exemption requires an accepted repository ADR")
        for name in designated:
            if Path(name).is_absolute() or ".." in Path(name).parts or any(c in name for c in "*?[") or f"`{name}`" not in record:
                raise ValueError("tier-3 file must be an exact path named in the ADR")
    failures = 0
    for path in files:
        data = path.read_bytes()
        name = path.relative_to(root).as_posix()
        text = data.decode("utf-8", errors="ignore")
        if name not in designated and site_values(text):
            public = config["visibility"] == "public"
            print(f"{'FAIL' if public else 'WARNING'} tier 3: {name} (value redacted)")
            failures += int(public)
    if failures:
        raise ValueError(f"privacy gate failed: {failures} finding(s)")
    print("PASS: privacy tier 3 (heuristic coverage; not proof of absence)")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["init"]:
            initialize(pattern_path(), ROOT)
        else:
            scan(ROOT, pattern_path(), source_files(ROOT), json.loads((ROOT / "project.json").read_text()))
    except (ValueError, OSError) as error:
        # Do not print exception paths/values from a pattern-file read failure.
        print(str(error) if isinstance(error, ValueError) else "FAIL: privacy file unavailable or unreadable")
        sys.exit(1)
