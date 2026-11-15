# Interaction Wireframes

Retained concepts only. The 2026-11-15 delivery target is a package and MCP server,
with no app/frontend. Review useful chat/report layouts at final documentation
review; do not implement a dashboard or redraw these during runtime work.

Low-fidelity information layouts for the coding chat and local setup. These are
editable Excalidraw scenes with SVG previews, not an implemented dashboard or a
commitment to a new desktop app. W01 illustrates the current MCP tools. W02-W08
are planned flows based on accepted requirements. Example tasks and values are
synthetic; exact copy and interaction controls remain design work.

## W01: Current Investigation Demo

![Current investigation chat: discover, inspect, confirm, then read honest task outcomes](wireframes/w01-current-demo.svg)

[Edit W01 in Excalidraw](wireframes/w01-current-demo.excalidraw).
The host controls presentation. The server exposes structured tools, not the boxes
or buttons pictured here. The displayed call totals match the offline demo.

## W02: Project Intake and Planning Consent

![Planned project brief, clarification, setup checks and consent before paid planning](wireframes/w02-project-intake.svg)

[Edit W02 in Excalidraw](wireframes/w02-project-intake.excalidraw).
Capture what to build and what counts as finished before choosing implementation.
Confirm planning scope and allowances before paid planning begins.

## W03: Permission and Budget Checklist

![Planned basic and all-approved permissions with explicit categories and limits](wireframes/w03-permission-checklist.svg)

[Edit W03 in Excalidraw](wireframes/w03-permission-checklist.excalidraw).
All-approved stays bounded by the selected scope, categories and budgets. Basic
mode requests additional authority at the agreed boundaries. Both need plan approval.

## W04: Plan Approval

![Planned task dependencies, acceptance criteria and explicit approval choices](wireframes/w04-plan-approval.svg)

[Edit W04 in Excalidraw](wireframes/w04-plan-approval.excalidraw).
The plan is inspectable and editable. Approval must refer to the current plan;
changed requirements return affected work for review.

## W05: Run Progress and Evidence

![Planned task phases, independent worktrees, evidence and honest usage totals](wireframes/w05-run-progress.svg)

[Edit W05 in Excalidraw](wireframes/w05-run-progress.excalidraw).
Show what happened and the next useful action. Progress requests do not need model
calls solely to ask whether work finished.

## W06: Blocked Task and Independent Work

![Planned escalation showing tasks waiting on input and independent work continuing](wireframes/w06-blocked-task.svg)

[Edit W06 in Excalidraw](wireframes/w06-blocked-task.excalidraw).
A blocked task also blocks its dependents. Other eligible tasks may continue.
Required unfinished work keeps the project incomplete.

## W07: Budget and Recovery Choices

![Planned limit notification with preserved work and explicit next-step choices](wireframes/w07-budget-recovery.svg)

[Edit W07 in Excalidraw](wireframes/w07-budget-recovery.excalidraw).
Distinguish Duet allowances, provider limits and unknown causes. Reconcile uncertain
attempts before retrying; a provider reset is not a larger approved Duet budget.

## W08: Final or Partial Handoff

![Planned evidence-based handoff with requirements, code, instructions and unfinished work](wireframes/w08-final-handoff.svg)

[Edit W08 in Excalidraw](wireframes/w08-final-handoff.excalidraw).
A final report can be a partial handoff. Show verified, failed, blocked and
unverified requirements rather than turning every run into a success message.

## Editing and Updating

1. Download a `.excalidraw` source file and open it in the Excalidraw editor using
   its open-file control. Keep private project content out of these public examples.
2. Edit labels, elements and layout. Save the `.excalidraw` file back to this folder.
3. Export SVG using the same basename. Keep the background enabled and export in
   light mode. Review the preview and update this page's explanatory text together.
4. Commit the source and matching SVG in the same documentation milestone as the
   related behavior change. Do not label a planned flow implemented without evidence.

Excalidraw was chosen for editable wireframes; Mermaid remains the source for
architecture and sequence diagrams. See the
[Excalidraw repository](https://github.com/excalidraw/excalidraw) and its
[official export utilities](https://docs.excalidraw.com/docs/@excalidraw/excalidraw/api/utils/export).
These original shapes use no copied upstream artwork. Excalidraw is a documentation
authoring tool, not a Duet runtime dependency. SDK 0.18.1 produced the SVG previews;
Mermaid 12.0.0 locally rendered the ten diagrams for review. Tool caches and review
screenshots remain ignored; only editable scenes and final previews are committed.

[Current system](current-system.md) | [Target system](target-system.md) |
[Visual guide](README.md)
