# Duet Visual Guide

These Mermaid diagrams and editable Excalidraw wireframes explain Duet. Update system
diagrams at major milestones and revisit wireframes before implementing their user
interactions. Avoid routine redrawing after small edits; visuals may lag between
milestones. Remind the user to review and polish this guide at the final documentation stage.

| Page | What it explains | Status |
| --- | --- | --- |
| [Current system](current-system.md) | D01-D04 investigation bootstrap; D11 shared state; D12 reservation/recovery; D13 workspace creation; D14 candidate capture; D15 evidence-based recovery | Implemented contracts; execution uses fixtures only; see platform validation |
| [Target system](target-system.md) | D05 product architecture, D06 planning, D07 build/review, D08 parallel work, D09 recovery, D10 delivery order | Planned, based on accepted product direction |
| [Interaction wireframes](wireframes.md) | W01 current demo, W02 intake, W03 permissions, W04 plan approval, W05 progress, W06 blocked task, W07 budget, W08 handoff | W01 illustrates current tools; W02-W08 are future concepts |

A wireframe shows what information a user sees and what they can do. It does not
commit us to a GUI framework, exact wording, or a new desktop app. The initial
surface is the user's coding chat plus local setup and saved reports. Visual boxes
represent possible chat responses or terminal panels, not shipped clickable widgets.

## Read and Maintain

- Every diagram has a stable ID and an explicit current/planned label.
- Current diagrams describe source behavior. Planned diagrams describe accepted
  requirements; open engineering decisions stay open in the linked specifications.
- Update diagrams at major system milestones and wireframes before the relevant
  interaction work, then perform a final review. Move a planned label only with evidence.
- Keep credentials, machine-specific paths, personal preferences and real run logs out.
- Review diagrams for readability and links before committing. A rendered diagram
  does not establish implementation or test coverage.
- Add a diagram when it answers a distinct question; avoid repeating the same large
  architecture picture on every page.

The wireframe page includes GitHub-readable SVG previews and editable `.excalidraw`
sources. Use Excalidraw for spatial interaction layouts and Mermaid for flows,
sequences and architecture; neither is a Duet runtime dependency.

Mermaid diagrams render inside GitHub Markdown. The upstream
[Mermaid repository](https://github.com/mermaid-js/mermaid) and
[GitHub diagram guide](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams)
explain the format. These are original Duet diagrams; no upstream artwork is copied.
The [official CLI](https://github.com/mermaid-js/mermaid-cli) can render them locally
for validation without becoming a Duet runtime dependency.

Requirements remain authoritative: [accepted decisions](../../product-decisions.md),
[MCP bootstrap](../../../specs/002-mcp-bootstrap/spec.md),
[project planning](../../../specs/001-project-planning/spec.md) and
[validation](../../validation.md).
