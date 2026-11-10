# Privacy scanner contract

`make check` scans tracked and nonignored worktree files, including binary bytes
for tier-2 matches. Symlink source files fail. Ignored design references are
not distribution files; they remain unmodified and must not be published.

1. **Secrets:** pinned Betterleaks blocks findings and errors; values are redacted.
   The local gate scans the distributable worktree. Full Git history scanning
   is an additional release requirement, not yet automated. The unchanged upstream
   filter has an accepted [detection limit](known-issues.md); no pass proves absence.
2. **Personal identifiers:** only `tools/privacy.py` reads the external file.
   Agents never read it. Default: `~/.config/mustertrol/personal-patterns.txt`;
   override with absolute `MUSTERTROL_PRIVACY_FILE`. Blank lines and `#` comments
   are ignored; other lines are literal UTF-8 strings (case-sensitive), stripped
   of surrounding whitespace. Missing/unreadable fails. Empty warns every run.
   Hits print only the repo path and a redacted marker, never a matching value.
3. **Infrastructure:** IPs, MACs, dotted internal hosts and non-example home paths
   are detected heuristically. Reserved documentation ranges, loopback,
   `example.com`, `home.arpa` and `/home/you` are permitted. Upstream HTTP URLs
   are excluded from tier-3 detection (they are references, not inventory).
   This means a real inventory value inside a URL needs human review. Exact
   designated paths in `project.json` need an ADR naming each path in backticks.
   Other hits block public repositories and warn on private ones. Single-label
   hosts, encoded data and some domain suffixes are not detected.

Run `make privacy-init` yourself. It creates the external file mode 0600,
refuses paths in any Git repository and symlinks, and never reads/overwrites an
existing file. It writes commented categories and placeholder examples from the starter template.
The user replaces them; a comment-only starter warns on every scan. The user
chooses storage/sync; the active file remains outside **all** repositories.

The fixed consumer scanner uses `PROJECT_PRIVACY_FILE`, defaulting to
`~/.config/repository-privacy/personal-patterns.txt`. mustertrol development
keeps its separate variable and default above; neither actual file is opened
or recreated by the implementation agent.

CI must mount/create patterns outside the checkout. Never give fork PRs secrets
or genuine personal patterns. For a clean synthetic matrix, use only a synthetic temporary
file and retain the warning; that does not prove an owner's data safe.
