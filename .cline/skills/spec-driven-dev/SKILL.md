---
name: spec-driven-dev
description: Enforce formal specification-driven development and BDD/TDD gates. Trigger when writing specs, planning features, or running TDD cycles.
---

# Spec-Driven Development Protocol

When this skill is invoked:
1. **Spec First:** Before generating code, check if a corresponding file exists in `/specs`. If not,
   write the specification using GIVEN/WHEN/THEN criteria, as a numbered requirement (`XXX-Rnn`) with
   a named scenario (`XXX-Snn`) beneath it, and as a child of `specs/000-vision.md`.
2. **Red-Green-Refactor:**
   - Write the failing unit, integration or UI test first, matching the spec scenario, and run it.
   - Verify it fails for the right reason (RED), and record the failure in the `PLAN.md` progress
     note.
   - Write the minimal implementation to pass (GREEN).
   - Run the slice gate, and at the end of the phase the full gate, before handoff.
3. **No Drift:** Never introduce behavior not documented in the specification, and never change or
   delete a test to make a run green (`.clinerules` section 4).
4. **Mocks Before UI:** For any user-facing change, get the design mocks approved before writing the
   screen or its test (`.clinerules` section 7).