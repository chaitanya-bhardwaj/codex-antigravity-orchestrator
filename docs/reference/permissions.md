# Permissions and User Agreements

Full-product policy, approved during planning. Current investigation code has its
own bounded read/check actions and does not implement these build permission modes.
The first MCP version exposes that existing investigation scope only.

## Before Work Starts

1. Explain project location, source access and selected lead/builder settings.
2. Confirm per-agent call allowances before paid planning.
3. Present requirements, tasks, dependencies and completion criteria.
4. Explain effective permissions, including overrides, and obtain plan approval.
5. Before dispatch, recheck the approved revision, scope and remaining allowance.

Default-selected checkboxes and model-generated consent text are not explicit user
approval. A local client must show the summary and capture the user's choice.

## Initial Presets

| Action | Basic approvals | All approved within confirmed scope |
| --- | --- | --- |
| Read project files | Allowed | Allowed |
| Edit project files | Allowed | Allowed |
| Run scoped checks/tests | Allowed subject to real execution restrictions | Allowed subject to restrictions |
| Install dependencies | Ask | Allowed if included in effective permissions |
| Delete project files | Ask | Allowed if included in effective permissions |
| Commit accepted local work | Automatic, explained during setup | Automatic, explained during setup |
| Merge into starting branch | Ask unless explicitly preapproved | Requires explicit setup preapproval or later approval |
| Push or deploy | Ask and must be in approved plan | Must be in approved plan and effective permissions |
| Switch to alternative runtime lead | Unavailable; removed from scope | Unavailable; removed from scope |
| Resolve repeated review disagreements | Lead decides; ask after bounded repeated failure | Lead may revise approach within scope; then block if unresolved |
| Change project requirements | New plan approval | New plan approval |
| Increase call allowance | Confirm revised settings | Confirm revised settings |

Users can override individual permissions. Deny takes precedence over the selected
preset. Display the final policy, not just its friendly mode name.

## Limits of Enforcement

A command called test can execute arbitrary project code. A prompt forbidding network
access does not itself block network access. The design must identify supported OS
and harness boundaries before claiming enforcement. Unsupported requested authority
or isolation blocks execution or requires a user-confirmed supported revision.

All-approved does not make unavailable credentials, operating-system permissions or
provider limits disappear. It does not authorize unrelated folders or new publishing
work outside the approved plan. Git undo does not undo remote publication or charges.

## Bootstrap Agreement

Registered trusted investigations only. User reviews exact configuration identity,
models/efforts, checks, execution policy and limits before launch. No model-supplied
shell commands, project editing, commits, pushes or deployments are added. One run
at a time. Closing the local MCP connection requests cleanup and stops the owned run.
Abrupt termination cannot guarantee cleanup/reporting; interrupted work remains explicit.
