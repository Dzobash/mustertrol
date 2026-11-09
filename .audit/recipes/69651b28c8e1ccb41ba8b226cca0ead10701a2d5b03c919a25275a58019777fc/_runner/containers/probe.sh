#!/bin/sh
# CONT-002, ADR 0026: repeated RUN steps must share the limited ancestor.
set -eu
group=$(sed -n 's/^0:://p' /proc/self/cgroup)
test "$group" = "$EXPECTED_SCOPE/build"
for pair in memory.max:536870912 memory.swap.max:0 pids.max:256; do
    test "$(cat "/sys/fs/cgroup$EXPECTED_SCOPE/${pair%:*}")" = "${pair#*:}"
done
read -r state < /proc/1/stat
state=${state##*) }
set -- $state
shift 16
test "$1" -ge 10
printf '%s\n' 'PASS: build ancestry, memory, swap, tasks and nice proof'
