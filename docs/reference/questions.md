# Full kickoff interview

Quick start asks output, location, visibility and AI tools. A supplied answers
file replaces questions. Every recommendation is shown in the complete record
and confirmed; questions without a recommendation remain open or are answered.
Compare monetary/operator and exit costs; the user decides. Profile follows
output; maturity starts at 1. No stacks ship in v1.

| Question / recorded key | Options | Recommendation; cost and exit cost |
| --- | --- | --- |
| Output / purpose, profile | software, infrastructure, docs | Discover from output; extra tooling costs maintenance, moving profile changes checks |
| Location / forge | any forge, `none` | No default; hosted service costs operation/accounts, migration moves issues/settings; none keeps local Git |
| visibility | public, private | No default; disclosure is hard to reverse; private needs access management |
| ai_tools, ai_data_allowlist, ai_recipients | chosen tools/providers/endpoints, empty = human only | No default; service/usage cost, switching requires adapter and privacy review |
| autonomy | strict, normal, full-auto | normal; approval effort versus automation scope; change by ADR |
| main_workflow | branch-owner, branch-agent, direct-main | branch-owner at every autonomy; merge effort, recover via history |
| review_timing | before-push, after-push | before-push; local session cost versus publishing before review; change by ADR |
| reviewers | one, more | one, more for risk or repeated new findings; review cost scales |
| container_engine | rootless-podman, docker, none | none in version 1; this answer is optional because no runner ships; other choices add setup and image/workflow migration cost |
| container_runner | optional module | false in v1: not shipped; engine choice grants no capability |
| secret_scanner | Betterleaks stable v1, another reviewed scanner | Betterleaks after maintenance check; choose explicit local setup or an upstream user route, see KICKOFF; switching needs a separate reviewed implementation |
| task_runner, hook, pin_file | make, plain-git via core.hooksPath, mise.toml | Only built-in v1 route; little setup, replacement rewires gate and hooks |
| dependency_updates | Renovate, Dependabot (GitHub only), not applicable without forge | by forge; service/config maintenance, switching moves configuration |
| scheduled_scan | none, forge-job, user-local-scanner | forge-job where available; scheduling/worker cost, moving jobs requires revalidation |
| pipeline_location | this-repository, shared-repository | this-repository; duplication versus coupling, exit copies pinned logic |
| licence | any | No default; Proposed blocks publication; relicensing needs rights review |
| tool_memory | off, on by ADR | off; on requires privacy and adapter review, removal may need data cleanup |
| visual_identity | now, later, never | No default; now costs design time; no module in v1 |
| tier3_files, tier3_adr | exact designated paths with accepted ADR, none | No default; exemptions need review; replace real values to remove exemptions |
| tier2_path | external user-selected path | No default; do not commit actual path; relocation changes local configuration |

With no forge, mark pull requests, CI, native forge security, update bots and
forge scan jobs not applicable. A local scheduled scanner remains an option.
Privacy, review, version pins and honest evidence still apply. Never request
real secrets or identifying values for the interview. Optional unresolved
choices stay Proposed; never infer a user's acceptance from a recommendation.
