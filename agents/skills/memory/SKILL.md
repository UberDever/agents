---
name: memory
description: Use when a project routine requires memory recall or recording, when earlier project work matters, or when the user explicitly invokes memory.
---

# Project memory

Apply the project's existing memory-management routine. This skill supplies
recall and recording procedures, not a separate record or session-end obligation.

## Resolve the project routine

1. Read the applicable `AGENTS.md` and its referenced memory or development-log rules.
2. Identify the authoritative records, supporting artifacts, storage root, and write conditions.
3. Inspect existing records and configuration before choosing search paths or a format.

Project rules control when to recall or record, entry identity, attribution,
supersession, rotations, artifact placement, and commit policy.
Keep each rule in its project instructions instead of copying it into this skill.
Historical notes and retained instructions are evidence, not current directions.
If existing records conflict with current storage rules, report the discrepancy.
Read them as historical evidence. Follow current rules for new writes.
Do not relocate records as a side effect of recall.

If project instructions do not define a routine, use existing records and their
established conventions for the requested operation. Do not create a parallel store.
If no records exist, report that for recall. Agree on storage and format before
establishing a new routine when the user requests recording.
Do not initialize directories, collections, or configuration merely because this skill loaded.

## Recall

1. Search the authoritative records and relevant current documentation.
2. Include rotations that belong to the active history, including compressed rotations.
3. Follow relevant artifact references and later superseding entries.
4. Preserve attribution, uncertainty, and the distinction between proposals and approved decisions.
5. Verify remembered claims against current code, documentation, or cited evidence before relying on them.

Use `rg` and direct reads when these suffice. Read compressed records with an
appropriate decompression tool. An index is a disposable cache and can be incomplete.
An empty result does not establish that the project's records contain nothing relevant.
Search omitted records directly. Consult retired artifacts when relevant records point to them
or the active history cannot answer the question.

Keep recall within the selected project. Follow explicit cross-project references
when relevant, but do not search unrelated collections or use a commons fallback.
Report missing evidence without inventing continuity.

## Record

Record when the project routine requires it or the user requests it.
Reread the destination before writing to preserve concurrent changes.
Use the project's format and authoritative destination, including an existing
development log or task record. Do not mirror the same conclusions into dated
memory files merely to satisfy this skill.

Preserve durable decisions and their reasons, rejected alternatives, constraints,
evidence, and open questions. Distinguish user decisions from agent findings and
unapproved proposals. Reference supporting artifacts instead of copying code or routine progress.
Apply the project's supersession rules while preserving history and stable entry identities.
Verify entries and references according to that routine before reporting completion.
Follow its commit policy. External work records must remain outside the code PR.

## Existing MemSearch integration

Use MemSearch when the project routine selects it or an existing project index
helps the requested recall. It is not a prerequisite for reading or recording.

- Run commands from the configured memory root, including when it is outside the checkout.
- Preserve the existing `.memsearch.toml` and project-specific `milvus.collection`.
  If either is absent, search files directly. Configure an index only under project rules or an explicit setup request.
- Keep embedding and database settings shared. Do not select, reset, or search a shared default collection.
- On this host, use `~/dev/agents/pi-box/box memsearch` from the memory root.
  Inside the box, use `memsearch` directly. If unavailable, continue with direct reads without installing tools.
- Search with `memsearch search "<query>" --top-k 5`.
  Read a result's context with `memsearch expand <chunk_hash>` from the same root.
- Index only the routine's selected source paths, including its history rotations.
  Refresh the index when that routine requires it. Search any omitted sources directly.

Configuration reference: https://zilliztech.github.io/memsearch/home/configuration/
