---
name: evolve-instructions
description: Integrate changes to AGENTS.md and agent skills while preserving existing behavior.
---

# Evolve Instructions

When adding, updating, or removing agent directions:

1. Identify the intended behavioral change. Describe what should happen differently.

2. Find relevant existing instructions across applicable AGENTS.md files, skills, and references. Search selectively.

3. Classify the change:
   - Addition: genuinely new behavior
   - Refinement: more precise existing behavior
   - Exception: conditional departure from a rule
   - Replacement: supersedes an existing rule
   - Conflict: incompatible requirements

4. Edit the smallest appropriate scope:
   - Keep each rule in one canonical location.
   - Modify existing rules instead of appending duplicates.
   - Preserve unrelated behavior.
   - Remove obsolete directions.
   - Do not silently resolve ambiguous conflicts.

5. Validate with examples:
   - New behavior must work.
   - Existing related behavior must still work.
   - At least one boundary case must be considered.
   - Prefer executable checks when available.

6. Report:
   - What changed and why
   - Which previous instructions were affected
   - What was tested and what remains uncertain
