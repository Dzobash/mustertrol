#!/bin/sh
# CONT-003, ADR 0026: these diagnostics supplement the host's authoritative proof.
set -eu
test ! -e /run/host
test -z "${SSH_AUTH_SOCK:-}"
test -z "${FLAGS:-}"
test -z "${HTTP_PROXY:-}"
test -z "${AGENT:-}"
test "$HOME" = /work/home
mkdir -p "$HOME"
printf '%s\n' 'PASS: writable per-run output' > /work/result.txt
test -f /src/Makefile
printf '%s\n' 'PASS: self-test recipe completed'
