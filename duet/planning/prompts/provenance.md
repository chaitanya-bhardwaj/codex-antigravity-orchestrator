# Embedded Planning Prompt Provenance

Adapted for Duet from GitHub Spec Kit v1.4.0, upstream:
https://github.com/github/spec-kit/tree/v1.4.0

Input templates from the generated, pinned local development scaffold:
- templates/spec-template.md: SHA-256 3945437fc35cd30a5b2bf7beea680337c3516826d3efa5a6b92c4a7eca1ba28e
- templates/plan-template.md: SHA-256 a828ad6206526574ab3fc99be6d0154588cb1c9774c5919d71b81ab5b2dbffa0

These identify the exact generated template inputs used for adaptation, not the
entire upstream repository. Their hashes match the local Spec Kit managed manifest.

Changes: combined requirement clarification and technical planning guidance into
one bounded JSON planning prompt; replaced development-command/branch instructions
with stable requirement/task IDs, source/permission boundaries, separate human
confirmations and dependency validation. Removed scaffolding for unrelated files.
Duet users do not install or invoke the development CLI. No upstream scripts execute
at runtime. Copyright and MIT terms are retained in LICENSE alongside this prompt.
