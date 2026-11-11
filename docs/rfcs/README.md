# Future Runtime RFCs

These are engineering outlines for accepted future scope. They are not executable
implementation specifications. Resolve their listed contracts through Spec Kit before
writing the corresponding runtime code. First implement the separately specified
MCP bootstrap, then planning and foundation work in dependency order.

| RFC | Scope | Prerequisites |
| --- | --- | --- |
| [RFC-001 Build and review](001-build-review.md) | Writable tasks, evidence and accepted results | Planning/approval and execution contracts |
| [RFC-002 Parallel runtime and recovery](002-parallel-runtime.md) | Task scheduling, independent ownership, pause/resume | RFC-001 and shared authority/budgets |
| [RFC-003 Completion and delivery](003-completion.md) | Integrated acceptance, handoff and optional publication | RFC-001/002 |

The [delivery roadmap](../delivery-roadmap.md) maps the finer milestones. RFC numbering
is a grouping of design discussions, not a second conflicting implementation order.
