# Check inventory

`make check` runs `tools/check.py` without downloading tools or modifying source.
Required tools: Python 3.11+ (stdlib only), Git and the gitleaks version recorded
in `mise.toml`. The gate uses the host Python; the isolated Copier image pins Python 3.14.10. Source code uses no
third-party Python packages. Missing scanners fail, never silently skip.

| Check | Level | Coverage |
| --- | --- | --- |
| Formatting | 1 | Final newline, trailing whitespace, Markdown title |
| Local links | 1 | Local Markdown target existence and repository boundary |
| Update conflicts | 1 | Inline conflict markers and .rej files |
| Privacy | 1 | gitleaks worktree; external literals; infrastructure heuristics |
| Commit messages | 1 | All existing commit subjects; separate commit-msg hook |
| Regression tests | 1 | Missing patterns, redaction, binary hits, init safety, public/private and ADR paths |
| Catalogue drift | 1 | Generated overview vs machine-readable metadata once milestone 2 ships |
| Higher maturity | 2/3 | Inactive; raising maturity currently fails instead of claiming readiness |

NOT RUN in the baseline: external URL availability, Markdown fragment anchors,
Python style formatter, Git-history secret scan, dependency vulnerability and
licence scan, image SBOM, native hook installation, real forge enforcement and
live deployments. These gaps block readiness claims; they are not passes.
GitHub/Forgejo/Gitea generation and CI are later milestones.

The baseline is intentionally small. Release-level supply-chain evidence and
profile/stack checks must be implemented before their milestones are shipped.
