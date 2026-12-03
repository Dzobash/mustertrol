override SHELL := /bin/sh
override .SHELLFLAGS := -eu -c

override FILE := $(value FILE)
export FILE

.PHONY: strip-metadata history-scan scanner check privacy-init setup merge
check:
	python3 tools/check.py

privacy-init:
	python3 tools/privacy_init.py

setup:
	git config --local core.hooksPath .githooks

# ADR 0059: the merge tool binds a reviewed head to a tested tree and needs
# the forge, so it is not distributed. The target says so in one line.
merge:
	@echo "FAIL: make merge needs tools/merge_pr.py, which this repository does not ship" >&2; exit 1

scanner:
	python3 tools/scanner.py

history-scan:
	python3 tools/history_scan.py

strip-metadata:
	python3 tools/strip_metadata.py -- "$$FILE"
