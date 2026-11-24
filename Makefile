override SHELL := /bin/sh
override .SHELLFLAGS := -eu -c
# CONT-001, ADR 0026: freeze caller data without evaluating Make expressions.
override RECIPE := $(value RECIPE)
override AGENT := $(value AGENT)
export AGENT RECIPE

.PHONY: history-scan scanner check privacy-init test container-run
check:
	python3 tools/check.py

privacy-init:
	python3 tools/privacy.py init

test:
	python3 -m unittest discover -s tests -v

container-run:
	@exec ./tools/container-run "$$RECIPE"

scanner:
	python3 tools/scanner.py

history-scan:
	python3 tools/history_scan.py
