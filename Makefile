.PHONY: check privacy-init test
check:
	python3 tools/check.py

privacy-init:
	python3 tools/privacy.py init

test:
	python3 -m unittest discover -s tests -v
