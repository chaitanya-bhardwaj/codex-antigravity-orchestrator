# Controlled Git Profile: workspace-git-v1

Implemented fixed profile. These are typed forms, not a generic run-any-Git API.
Changing a form/override changes the profile digest and requires deliberate capability
review. Unsupported forms fail closed. The executable and Git toolchain remain trusted.

## Environment and fixed prefix

Start from an OS execution whitelist: PATH, SYSTEMROOT/SystemRoot, WINDIR, COMSPEC,
PATHEXT, TEMP and TMP when present. Do not inherit GIT_*, SSH_ASKPASS, shell/editor,
trace, credential, proxy or model-provider variables. Set LC_ALL=C explicitly.
Every production command uses the following controlled values:

| Setting | Exact value |
| --- | --- |
| Global argv prefix | --no-pager --no-replace-objects --no-lazy-fetch --no-optional-locks --literal-pathspecs |
| GIT_CONFIG_NOSYSTEM / GIT_ATTR_NOSYSTEM | 1 / 1 |
| GIT_CONFIG_GLOBAL / GIT_CONFIG_SYSTEM | Absolute owned empty regular file |
| GIT_TERMINAL_PROMPT / GIT_OPTIONAL_LOCKS | 0 / 0 |
| GIT_NO_LAZY_FETCH / GIT_NO_REPLACE_OBJECTS / GIT_LITERAL_PATHSPECS | 1 / 1 / 1 |
| core.hooksPath | Absolute owned empty directory, checked before mutation |
| core.attributesFile / core.excludesFile | Absolute owned empty regular file |
| core.fsmonitor / core.autocrlf / core.ignoreStat | false / false / false |
| core.eol / i18n.commitEncoding | lf / UTF-8 |
| core.splitIndex / core.untrackedCache | false / false |
| gc.auto / maintenance.auto | 0 / false |
| commit.gpgsign / tag.gpgSign | false / false |
| protocol.allow / submodule.recurse | never / false |

The rows beginning core/gc/maintenance/commit/tag/protocol/submodule/i18n are fixed
-c overrides. Paths are argv values, never shell text. Working directory/git-dir and
work-tree are selected by a verified typed repository/workspace handle, not inherited
environment. No caller-provided -c, Git executable, ref, arbitrary revision expression
or extra option is accepted. Drop the default inherited index override; only a private
capture handle may set GIT_INDEX_FILE to an owned operation-private absolute path.

Only commit-tree gets GIT_AUTHOR_NAME/GIT_COMMITTER_NAME=Duet,
GIT_AUTHOR_EMAIL/GIT_COMMITTER_EMAIL=checkpoint@duet.invalid, and the same persisted
GIT_AUTHOR_DATE/GIT_COMMITTER_DATE (Unix seconds plus +0000). Its UTF-8 message is
Duet candidate <workspace_id>/<candidate_id> plus newline. No -S or editor/signing helper.
Author/time/message are persisted before object creation, not inferred from personal config.

## Typed command forms

RO denotes read-only metadata/object inspection after the fixed prefix. Parameters
are generated/validated full IDs, paths and fixed formats; angle brackets are types,
not shell substitution. NUL-delimited output is decoded strictly with explicit limits.

| Context | Allowed forms |
| --- | --- |
| Capability/identity RO | --version; rev-parse --show-toplevel, --absolute-git-dir, --git-common-dir, --show-object-format, --is-bare-repository, --is-shallow-repository; rev-parse --verify HEAD^{commit}; symbolic-ref -q HEAD |
| Attribute capability RO | var GIT_ATTR_SYSTEM must return exit 1 and no value with system attributes disabled; var GIT_ATTR_GLOBAL must resolve to the owned empty file |
| Configuration RO | config --includes --null --list --show-origin; capture bounded bytes for hashing/key checks only, never log secret-bearing values |
| Refs/registration RO | worktree list --porcelain -z; for-each-ref --format=%(refname)%00%(objectname)%00 -- refs/heads or the generated task-ref namespace; symbolic-ref -q <owned-task-ref> to reject symbolic ownership |
| Tree/blob/commit RO | ls-tree -r -z -l --full-tree <full-commit>; cat-file -t/-s <full-object>; cat-file blob <full-blob>; cat-file commit <full-expected-commit> for exact recovery verification, output <=32 KiB |
| Index/untracked RO | ls-files -z --stage; ls-files -v -z; ls-files --others --exclude-standard -z; ls-files --others --ignored --exclude-standard -z |
| Diff RO | diff-index --cached --raw -z --no-renames --no-ext-diff --no-textconv <full-parent>; diff-files --raw -z --no-renames --no-ext-diff --no-textconv; diff-tree --no-commit-id -r --raw -z --no-renames --no-ext-diff --no-textconv <full-parent> <full-candidate> |
| New task metadata | worktree add --no-checkout --lock --reason <owned-reason> -b <derived-branch> <derived-path> <full-base> |
| Owned worktree index only | read-tree <verified-base> and checkout-index --all only for empty just-created materialization, without --force or -u; conditional native index replacement for capture as described below |
| Private candidate index only | read-tree <full-parent>; update-index -z --index-info with generated mode/blob/path records; write-tree |
| Candidate objects | hash-object -w --no-filters --stdin over captured bytes; commit-tree <full-tree> -p <full-parent> with the fixed persisted attribution/message |
| Owned task ref only | update-ref --no-deref <owned-task-ref> <expected-new-commit> <expected-old-parent> |
| Confirmed clean removal only | worktree unlock <verified-owned-path>; worktree remove <verified-owned-path>, without force |

Index-info entries are mode SP full-object-id TAB literal-path NUL, with only stage
zero. Deletion uses mode 0 and an object-format-sized zero ID. New files use 100644;
unchanged existing 100755 may be preserved, never introduced or changed. No index
mutation is permitted through a starting-repository handle. Ref updates are limited
to the derived direct task ref; existing user refs are never update targets.

Capture synchronizes its task index through Git's exclusive `index.lock` protocol.
After publication, save the expected private-index digest and sync phase, acquire
only the verified task Git directory's index.lock with exclusive creation, compare
the existing index bytes with the displayed digest, fsync the prepared bytes and
replace that index. This avoids a check-then-read-tree race that could overwrite
external staging. A pre-existing lock or changed index leaves publication uncertain;
neither is overwritten. No new Git subprocess is launched for this native metadata
step. Record successful synchronization before attaching the candidate. These locks
coordinate cooperative Git writers; they cannot freeze arbitrary outside processes.

The fixed for-each-ref format still adds one LF after each NUL-terminated record;
parse and validate that separator explicitly. Paths/refs cannot contain control
characters under the portable-name rules. No caller-supplied format string is allowed.

Fixture bootstrap alone may init/add/commit the freshly allocated disposable source
repository to create its first base. That helper accepts no existing target or caller
commands and uses the same disabled-automation environment. These are NOT production
workspace controls. clone/fetch/pull/push, checkout/switch/reset/clean, merge/rebase,
worktree repair/prune, branch deletion, gc, arbitrary helpers and config writes are absent.

## Preflight ordering and configuration rejection

The profile applies from the FIRST repository query, including approval/source
freshness checks. WorkspaceService must not call the existing unprofiled
planning.service.git or the current inspect_source/_approved chain indirectly.
Extract/reuse raw selected-file reading and pure run/approval validation separately;
provide a trusted profile-backed source-context inspector for workspace controls.
Keep existing planning/execution defaults unchanged. On supported clean bases the
observed context must match the existing approved context shape/identity exactly;
unsupported conversion or dirty context blocks before mutation. Tests must fail if
any workspace path reaches the old Git helper, including preview and stale teardown.

Before content-diff/checkout commands: validate main .git directory identity and
canonical paths; query only safe identity/config/tree forms; reject special repository
states/configuration; then compare raw files/index/base and approved context.
Do not let a content-diff run first and discover an unsafe filter afterward.

Reject any filter.* key, repository .gitattributes in tracked or present working
directories, and nonempty info/attributes. Disable system/global attributes as above.
Reject unborn/detached/shallow/promisor/partial repositories, object alternates,
grafts/replace refs, submodule/gitlink entries, sparse/custom worktree config, staged
conflicts or assume-unchanged/skip-worktree flags, and active merge/rebase/cherry-pick
or revert state. Initial supported repository extensions are objectFormat=sha256
when appropriate; others, including a non-files ref backend, are unsupported here.
Absent objectFormat means sha1. No effect is authorized by an unrecognized extension.

Configured hooks, fsmonitor, signing or diff helpers are never used: fixed overrides
and command forms suppress them; any required behavior outside this profile blocks
the operation. Capture/reference updates and clean teardown recheck this profile;
stale plan teardown is not permission to use a changed unsafe Git configuration.

Probe required global flags, NUL parsing, raw hashing and command forms in a disposable
capability fixture. Unsupported flags/features are capability_unavailable, not silently
omitted or converted into successful feature skips. Native Windows/Linux tests must
include executable trap helpers and assert their markers remain absent. Passing
--version alone is not capability proof. Local Git 2.50.1.windows.1 accepted the fixed
global flags during design research; full profile enforcement remains unimplemented.

## Boundaries and references

Native attribute checks use Git's own logical-variable interface, including a test
counter-probe with system attributes enabled. This verifies the installed Git's
interpretation of the control, without modifying its system configuration. See
[git-var](https://git-scm.com/docs/git-var). Failure to expose the required controls
is capability_unavailable; no flag is silently dropped. Fixture planning uses the
same profile-backed source inspector, while existing planning/execution defaults
remain unchanged.

Use data-model.md's existing byte/count/deadline limits. This profile suppresses
specified Git automation, not arbitrary OS/network access by a hostile local process
or a modified Git binary. Missing effective restrictions block mutation.

Primary references: [Git options/environment](https://git-scm.com/docs/git),
[configuration](https://git-scm.com/docs/git-config),
[index-info formats](https://git-scm.com/docs/git-update-index), and Git's
[attribute-system implementation](https://github.com/git/git/blob/master/attr.c)
for GIT_ATTR_NOSYSTEM. The latter is a source-level behavior; verify it in the native
profile tests rather than inferring support from an environment variable's presence.
