"""Validate confirmed answers without inferring authorization or doing I/O."""

from pathlib import Path


def metadata_paths(config):
    names = config.get('metadata_files', [])
    adr = config.get('metadata_adr')
    if not isinstance(names, list) or any(not isinstance(n, str) for n in names):
        raise ValueError('metadata_files must be a list of exact paths')
    for name in names + ([] if adr is None else [adr]):
        if (not isinstance(name, str) or not name or Path(name).is_absolute()
                or Path(name).as_posix() != name or '..' in Path(name).parts
                or name == '.' or any(c in name for c in '*?[\\`\n\r\0')):
            raise ValueError('metadata paths must be canonical exact repository paths')
    if len(set(names)) != len(names):
        raise ValueError('metadata_files must not repeat paths')
    if names and (adr is None or not adr.startswith('docs/adr/') or not adr.endswith('.md')):
        raise ValueError('metadata files need metadata_adr in docs/adr/')
    if not names and adr is not None:
        raise ValueError('metadata_adr needs metadata_files')
    return names, adr


def validate(config):
    choices = {
        "visibility": {"public", "private"},
        "profile": {"software", "infrastructure", "docs"},
        "autonomy": {"strict", "normal", "full-auto"},
        "main_workflow": {"branch-owner", "branch-agent", "direct-main"},
        "review_timing": {"before-push", "after-push"},
        "container_engine": {"rootless-podman", "docker", "none"},
        "tool_memory": {"off", "on"},
    }
    for key, options in choices.items():
        value = config.get(key, "none" if key == "container_engine" else None)
        if not isinstance(value, str) or value not in options:
            raise ValueError("missing or invalid kickoff answer: " + key)
    for key in ("purpose", "forge", "template_version"):
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise ValueError("missing kickoff answer: " + key)
    if config.get("answers_confirmed") is not True:
        raise ValueError("kickoff answers must be shown in full and confirmed")
    if type(config.get("reviewers")) is not int or config["reviewers"] < 1:
        raise ValueError("at least one independent reviewer is required")
    if config.get("container_runner") is not False:
        raise ValueError("v1 has no consumer container runner module")
    for key in ("ai_tools", "ai_data_allowlist"):
        values = config.get(key)
        if not isinstance(values, list) or any(not isinstance(x, str) or not x for x in values) or len(set(values)) != len(values):
            raise ValueError("invalid kickoff list: " + key)
    mapping = config.get("ai_recipients")
    if not isinstance(mapping, dict) or set(mapping) != set(config["ai_tools"]):
        raise ValueError("every AI tool needs an explicit recipient mapping")
    if any(v not in config["ai_data_allowlist"] for v in mapping.values()):
        raise ValueError("AI recipient is outside the receiving-data allowlist")
    if config.get("maturity") != 1:
        raise ValueError("higher maturity checks NOT RUN: not implemented in v1")
    if type(config.get("produces_runtime")) is not bool:
        raise ValueError("runtime output applicability must be recorded")
    expected = "required" if config["produces_runtime"] else "not-applicable"
    if config.get("logging_applicability") != expected:
        raise ValueError("structured logging cannot be disabled for runtime outputs")
    metadata_paths(config)
