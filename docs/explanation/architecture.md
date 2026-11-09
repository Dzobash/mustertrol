# Architecture

The template separates four kinds of decision: standard for everyone, kickoff
choice, private preset outside this repository, and mustertrol development
policy. Only the first two ship. ADRs 0027–0029 record the owner-confirmed split,
creation route and small v1 scope; historical ADRs remain unchanged.

`template/files/` contains every fixed consumer file. Its manifest says which
files apply to the answers. The AI copies them exactly and writes tailored
README, ADRs, requirements, project.json, language/content checks and forge CI
where applicable. The stdlib sample assembler tests the same manifest without
an AI. There are no fixed stacks or forge files in v1.

Seven starter standards are active. The remaining catalogue is available and
activated only by user ADR. Autonomy and how changes reach main are independent
answers interpreted by the fixed AGENTS.md. Diátaxis separates tutorials,
how-tos, references and explanations; docs belong next to relevant changes.

mustertrol's own rules, runner, audit evidence and design material stay outside
the fixed tree. ADR 0026 still governs development containers and the owner's
gate remains open. Creation needs git and file access, not that runner. No
consumer module or automated update mechanism ships in v1. Record template
version and answers for later proposed, reviewed branch updates.
