# Documentation Website Plan

Status, 2026-11-15: optional backlog, outside the package/MCP release gates. The
required documentation lives in repository Markdown. No site implementation or
deployment should delay working package installation and MCP usage.

Earlier intent: publish a dedicated software-documentation site explaining Duet's
concepts, installation, usage and reference. This page plans it; no website is built
or deployed in the documentation baseline.

Earlier priority: final project stage, after core functionality. Current checkpoint is the
repository content and navigation plan. No framework, renderer or deployment work
has started, so no site implementation needs finishing now.

## Content Source and Navigation

Repository Markdown is the single source for both GitHub reading and the future site.
Use these sections, already represented by docs/ pages:

1. Start: introduction, status and quickstart.
2. Concepts: roles, tasks, approvals, worktrees, calls and recovery.
3. Guides: current prototype, MCP usage, building projects and troubleshooting.
4. Reference: permissions, tool/config/agent contracts and errors.
5. Engineering: architecture, ADRs, test strategy and roadmap.
6. Contributing: workflow, local verification, documentation changes and third-party notices.

Keep detailed feature specs discoverable for contributors without making them the
first page a beginner reads. Avoid duplicating commands in several pages when one
canonical reference can be linked.

## Status and Version Policy

Every guide identifies current, unreleased or future capability. Example commands
for unavailable modules must be labelled before the command. Preserve older release
docs when behaviour changes. Display the release/version and source revision used
for each published build. Unreleased docs must never masquerade as stable instructions.

## Site Acceptance Requirements

- Search, readable navigation, stable URLs and links from errors/reference pages.
- Usable on mobile and keyboard, visible focus, accessible headings and code blocks.
- Copyable commands with shell/working-directory context.
- Links, code examples and current/future labels checked before publication.
- Public output excludes private reports, logs, local configurations and run state.
- No claims of MCP/build support until the corresponding runtime checks pass.
- A new contributor can find setup, usage and troubleshooting without private knowledge.

## Implementation and Hosting Decisions

Choose a maintained static documentation generator after comparing Markdown handling,
search, accessibility, release versioning, local preview and build maintenance against
these requirements. The current Python project does not force the site framework.
Generator, theme, domain and hosting are deliberately unselected. No public deployment
or domain purchase is authorized by this planning document.

A later site specification should define preview/build commands, hosting permissions,
publishing workflow and rollback. Keep page content reusable so a framework choice
does not rewrite the product requirements. User approval of the rendered result and
publication scope precedes first public release.
