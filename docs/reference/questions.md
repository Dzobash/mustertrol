# Planned Copier questions

The questionnaire is specified here; it is not implemented until the template
milestone. The owner reviews the complete answer set before generation.

| Answer | Meaning |
| --- | --- |
| project_name, description | A repository-safe name and plain purpose; no personal identifiers |
| profile | software, infrastructure or docs, based on the output |
| stacks | Optional static-site/Hugo, OpenTofu, Kubernetes; combinable |
| forge | github, forgejo or gitea; no implicit visibility |
| visibility | public or private; never relax tiers 1 or 2 |
| maturity | Start at 1; 2 before release/deploy; 3 before others rely on it |
| ai_tools | Which CLI adapters to generate; an empty list permits manual work |
| ai_data_allowlist | Named providers/endpoints allowed to receive content, plus tool-to-recipient mapping |
| pipeline_location | This repo by default, or an explicitly chosen shared repo |
| visual_identity | now, later or never; now starts exploration, not a preset logo |
| dependency_updates | Renovate, or Dependabot on GitHub only |
| tier3_files | Exact inventory/vars paths plus the authorizing ADR |

Do not store secrets, tokens, sensitive URLs or the external tier-2 patterns in
answers. A pattern example is not an answer. An undecided nonessential choice
becomes Proposed; a missing required choice stops generation.
