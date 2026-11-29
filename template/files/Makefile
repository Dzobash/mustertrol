override SHELL := /bin/sh
override .SHELLFLAGS := -eu -c

override FILE := $(value FILE)
export FILE

.PHONY: strip-metadata history-scan scanner check privacy-init setup
check:
	python3 tools/check.py

privacy-init:
	python3 tools/privacy_init.py

setup:
	git config --local core.hooksPath .githooks

scanner:
	python3 tools/scanner.py

history-scan:
	python3 tools/history_scan.py

strip-metadata:
	python3 tools/strip_metadata.py -- "$$FILE"
