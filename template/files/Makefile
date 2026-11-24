override SHELL := /bin/sh
override .SHELLFLAGS := -eu -c

.PHONY: history-scan scanner check privacy-init setup
check:
	python3 tools/check.py

privacy-init:
	python3 tools/privacy.py init

setup:
	git config --local core.hooksPath .githooks

scanner:
	python3 tools/scanner.py

history-scan:
	python3 tools/history_scan.py
