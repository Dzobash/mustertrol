# Requirements

- TOTAL-001: The command MUST sum integer arguments, including negative values.
- TOTAL-002: With no input it MUST explain why work was skipped.
- LOG-001: One fixed-message record MUST go to stdout with the decision and reason.
- LOG-002: JSON and terminal key-value forms MUST preserve the same keys and types.
- LOG-003: Invalid integer input MUST return 2 without logging its value.

A record is one event. The JSON form is for machines; key-value output is for
terminal reading. No collector, server, remote source or external data is used.
