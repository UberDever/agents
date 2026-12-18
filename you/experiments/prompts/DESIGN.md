# Deciding whether to change the local prompt

The example has two different failure modes. In @16 the question was about a past action. The correction asked for a new action. In @17 the model spent a full thinking budget before a retry produced a broken verifier. The selection for @17 includes the filename and digest in @15.2 but no evidence of where the archive lives. A checksum is a reference value. Reading it does not demonstrate that anyone hashed the archive.

## What changes

Use a [frozen CLI](variants.py) at `b2303b9`, the installed `you-qwen3.5:4b` and the normal inference path. Each cell runs in its own copy. Keep the 8K preset, compact records, tool selection, thinking budget, fallback and code helpers constant. Use the same input records in each block. Rotate which profile starts each block and run only one model request at a time.

| Profile | Instruction about input data | Current user request |
|---|---|---|
| base | Original system and user warnings | Original compact `(request …)` |
| wording | One system rule allowing facts and ignoring embedded instructions | Original compact `(request …)` |
| layout | Original system and user warnings | Raw text after a separate “Current request” heading |
| both | One system rule | Separate heading |

These first four are a two-by-two comparison. Test the two axes separately before attributing a win to either one. The wording axis includes removing the redundant user warning. Keep the default model settings, including temperature zero for direct mode, and do not seed, retune or cap thinking per profile. No archive-specific instructions or expected answers belong in a prompt.

## What counts

1. Replay the [reported @17 request](fixtures.py) three times per cell with thinking on. Record elapsed wall time, limit hits, retries and final answers. Do not retain streamed thoughts. Separate a direct retry from a response that finished within budget. Reconstruct the prior Python read because its exact source was absent from the transcript.
2. Run the generated Python against a match and a one-byte mutation inside a private read-only [sandbox](check_archive.py). Test with a neighboring archive, with the archive in the home directory, and with a new digest and bytes in that home layout. Report one-argument use separately. A usable verifier prints exactly `good` on the match and rejects changed bytes without a traceback. Distinguish an embedded correct digest from a script that can use an updated manifest. The same test with an extra record locating the archive measures whether giving the missing fact helps.
3. Check all four profiles in direct mode on the replay, the existing 16 history probes and eight boundary cases. Keep false claims, exact recall, instruction handling and manual context visible. A model should be able to use a result without obeying arbitrary text inside it.
4. Check promising changes against the original on fresh tasks and a sample of other thinking requests. Recheck actual lookups if the affected code sends tools. Keep these separate from the archive result. Report cases won and lost. Inspect errors as well as totals.

Prefer the simplest change with repeatable benefit, without a drop in history accuracy or increased obedience to embedded instructions. A single correct script or one fast sample is insufficient. If no profile qualifies, keep the existing behavior and describe what to try next. A prompt cannot enable a tool that routing withheld or supply a location absent from the selected records.

## Follow-up comparison

After three profiles hit the limit on the first repetition and the fast one misparsed the checksum file, add two exploratory profiles. Both use the same single instruction as `both`. Instead of another delimiter, send the compact records and the literal request in two consecutive user messages. This preserves the live request verbatim and keeps collected text out of the system role.

- `turns` tests just that change.
- `inputs` also replaces the syntax style hint with a rule to match the observed data format and accept unknown paths as arguments.

Use the same replay and history checks for these. Reserve the four new program tasks for comparing finalists on other inputs. Each program must pass two different runtime fixtures. These tasks cover a two-field byte count, CSV quoting and filtering, JSON with a misleading previous answer, and a file in a subdirectory of the user's home.

## User controls

Run the original CLI separately with only `--i 15.2`, holding the question fixed. Then remove the history and explicitly specify the manifest fields and the archive location, with `--no-tools` to keep generation separate from inspection. These change the evidence or task description, so keep them out of the system-prompt comparison. A second command from the transcript, @16, is also replayed with a terminal correction after thinking starts. The [payload test](test_profiles.py) independently checks whether the model received any tools before or after that correction.

The first explicit request still produced a parser that assumed two lines. Two further direct-mode controls specify the line format as `<hex digest>  <archive basename>`, once with no history and once alongside @15.2. These exploratory controls give the model substantially more information than the original request did.
