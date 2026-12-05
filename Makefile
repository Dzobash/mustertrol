override SHELL := /bin/sh
override .SHELLFLAGS := -eu -c
# CONT-001, ADR 0026: freeze caller data without evaluating Make expressions.
override RECIPE := $(value RECIPE)
override AGENT := $(value AGENT)
export AGENT RECIPE

override FILE := $(value FILE)
export FILE

# ADR 0059 and issue #15: run from a clean checkout whose HEAD equals the
# freshly fetched target tip; the merge binds a reviewed head to a tested tree
# and enforces the base scope guard, with both inputs frozen as plain data.
override PR := $(value PR)
override REVIEWED := $(value REVIEWED)
export PR REVIEWED

.PHONY: strip-metadata history-scan scanner check privacy-init test container-run example sync-tools setup merge
# template/files/tools/ is canonical. tools/ holds generated copies for this
# development gate plus the root-only files listed in tools/tool_tree.py. The
# gate is root-only; the shipped check.py stays consumer-only.
check:
	python3 tools/dev_check.py

setup:
	python3 tools/setup_hooks.py

merge:
	python3 tools/merge_pr.py "$$PR" "$$REVIEWED"

privacy-init:
	python3 tools/privacy_init.py

test:
	python3 tools/dev_check.py --test

example:
	python3 tools/tool_tree.py --example

sync-tools:
	python3 tools/tool_tree.py --root

container-run:
	@exec ./tools/container-run "$$RECIPE"

scanner:
	python3 tools/scanner.py

history-scan:
	python3 tools/history_scan.py

strip-metadata:
	python3 tools/strip_metadata.py -- "$$FILE"
