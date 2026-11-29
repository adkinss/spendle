---
name: spec-driven-dev
description: Enforce formal specification-driven development and BDD/TDD gates. Trigger when writing specs, planning features, or running TDD cycles.
---

# Spec-Driven Development Protocol

When this skill is invoked:
1. **Spec First:** Before generating code, check if a corresponding file exists in `/specs`. If not, write the specification using GIVEN/WHEN/THEN criteria.
2. **Red-Green-Refactor:** 
   - Write the failing unit/integration test first matching the spec scenario.
   - Run the test suite to verify failure (RED).
   - Write the minimal implementation to pass (GREEN).
   - Verify linting and tests pass before committing.
3. **No Drift:** Never introduce behavior not documented in the specification.