"""One Conventional Commit rule shared with commit-msg and the history gate."""
import re
import sys
from pathlib import Path

RULE = re.compile(r"^(feat|fix|docs|test|chore|build|ci|refactor|perf|style|revert)(\([a-z0-9][a-z0-9/-]*\))?!?: .+")


def valid(message):
    return bool(RULE.fullmatch(message.splitlines()[0])) if message else False


if __name__ == "__main__":
    if len(sys.argv) != 2 or not valid(Path(sys.argv[1]).read_text(encoding='utf-8')):
        print("FAIL: use a Conventional Commit subject (type: purpose)")
        sys.exit(1)
