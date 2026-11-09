# Round 2 builder evidence

Model/provider: GPT-6.1-Sol / OpenAI. Stopped at the completed milestone-3
boundary under the brief's smaller-working-delivery rule. This is **not the
complete v1 generator**. The README and kickoff guide state that plainly.

## Commits

- `63a2cf3`: milestone 1 foundation, bootstrap docs, owner decisions, scanner,
  gate, digest/snapshot/hashed-lock container and hardened wrapper.
- `953ddc6`: milestone 2, 31 standards, metadata/overview drift check, patterns.
- `4eefa14`: milestone 3, interview and owner-decision kickoff sequence.
- The evidence/hardening commit following these adds no generator capability.

## Executed

- `make check` passed at every milestone using a scratch-only empty synthetic
  privacy file. Its empty-file warning is expected and does not prove the
  owner's identifiers absent. Owner patterns were never read.
- Gitleaks 8.24.3 compiled from its exact Go module into scratch, with the
  correct upstream version field; no system-wide tool install.
- Built the tool image using Python 3.14.10 slim-trixie's recorded digest,
  signed 2026-11-08 Debian/security snapshots, hash-locked binary wheels,
  no dependency resolver, and a successful `pip check`.
- Docker `./mustertrol version` succeeded with offline, non-root, dropped
  capabilities and read-only root/template settings. Shell syntax passed.
- Separate scratch fixture (not a mustertrol variant): actual offline container
  copy from tag v0.1.0, update to v0.2.0, owner skip-file preservation,
  unchanged literal Go/HCL/Helm braces, advanced template README and answers.
- Regression tests cover missing/empty files, binary/redacted hits, safe init,
  Git boundaries, public/private behavior, accepted exact-path ADR exemptions,
  nonregular pattern files, invalid visibility, wrapper restrictions and
  catalogue drift, dropped IDs, activation changes and path boundaries.

## NOT RUN / not shipped

| Required generated variant | Render | make check |
| --- | --- | --- |
| Software + static-site, GitHub/public | NOT RUN | NOT RUN |
| Infrastructure + OpenTofu + Kubernetes, Forgejo/private | NOT RUN | NOT RUN |
| Docs, Gitea/private | NOT RUN | NOT RUN |

These require milestone 4's actual `copier.yml` and template tree, which do not
exist yet. The scratch fixture is only wrapper evidence.

Also unrun/unshipped: full template/update conflict matrix; policy adapter
generation/drift and forbidden-tool checks; stack validators; dependency bot,
issue/PR templates and CODEOWNERS output; image SBOM/vulnerability/licence
scans and Renovate image maintenance; Git-history secret scan; native hook
installation and hook execution; mise installation; rootless Podman image
build/runtime; image architectures other than Linux amd64; external link and
Markdown fragment checks; Python style formatting; real Forgejo plus runner,
Gitea/GitHub enforcement, OIDC and tool settings compatibility; visual-identity
module sources/PNG/contrast checks and optional family pattern.

No CI workflow has been run or published. No push, remote or forge action was
performed. The owner design directory was never edited or committed by the
builder; only the owner-updated round-2 brief differs from the initial snapshot.
The apptrol visual references were not read because milestone 7 was not begun.

## Trust and next work

Milestones 4–7 remain. Finish the generator, all three required render/gate
variants and update ownership/conflicts before release. Then add stacks, matrix
and isolated Forgejo runner CI, image SBOM/vulnerability evidence, and identity.
Licence, disclosure contact and mustertrol identity remain Proposed. No logo.

Departures: immutable local image ID instead of a published registry digest
because no image or remote is published; Linux amd64-only wheel lock; explicit
exclusion of owner-supplied design material from distribution; limited tier-3
heuristics including URL exclusion. These are documented limits, not silent
substitutions. All dependencies remain unaudited code despite hash identity.
The complete image has not been vulnerability-cleared.

Temporary `uvx` fetched Copier 9.6.0 into scratch before the container owner
update. No later host pip/uv/pipx install was used. The initially fetched
bookworm/full images were rejected; final builds use slim-trixie only.

Review hardest: scanner failure/redaction/exemption boundaries; wrapper mounts,
argument restrictions, UID and image trust; lock completeness and signed apt
snapshot; catalogue completeness vs real check coverage; no proposed choice
silently accepted; documentation honesty about all missing milestones.
