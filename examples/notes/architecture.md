# RelayOS Architecture Notes

RelayOS uses SQLite state persistence so interrupted workflows can resume cleanly via `recover`.
High-risk actions such as creating a GitHub release require human-in-the-loop approval before execution.
