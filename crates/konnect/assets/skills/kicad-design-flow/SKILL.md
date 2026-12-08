---
name: kicad-design-flow
description: |
  The standard staged procedure for designing a new circuit or PCB: specification
  (accepted by the user), then parts and schematic, then SPICE validation of the
  schematic, which the user accepts in a schematic review before any layout, then layout
  and post-layout verification. Triggers on: "design a board", "design a power supply",
  "new design", "I need a converter that", "build a circuit for", "start a PCB", "make a
  24 V to 5 V supply", any request to create a design from requirements.
argument-hint: "[what the circuit must do]"
---

# Staged Design Flow with User Gates

A new design proceeds in stages, and **the schematic is simulated before any layout
work**. A problem the simulation finds (an inductor that saturates, a divider outside
the accuracy window) is then fixed in the parts or schematic while it is cheap, instead
of after a layout has been built on them.

The user decides at two gates: what the design must achieve (the specification), and
whether the simulated schematic is good enough to lay out (the schematic review). At
each gate the assistant writes a record, shows a summary, and **stops** until the user
accepts it in their own words.

Write the records with the `design` toolset (`load_toolset("design")`); stages 3 and 5
use `simulation`. They live in the KiCad project folder:

| File | Stage |
|---|---|
| `design/01_specification.pdf` | 1. Specification (gate 1) |
| `design/02_part_selection.pdf` | 2. Parts and schematic (accepted with the review) |
| `design/03_schematic_review.pdf` | 3. Schematic simulation (gate 2) |
| `iteration<N>/` (each pass: `sim/scripts`, `sim/inputs`, `sim/results`, `sim/figures`, `reports`) | 3. pre-layout and 5. post-layout verification (`kicad-simulation`) |

The user reads the PDFs; Word is added (`documents=["pdf", "docx"]`) only when they
ask. Each record's JSON, the source of truth the tools read, is kept apart in
`design/records/`. `sim_design_status` returns the stage, the verification runs, and the
next step the gates allow; call it first when resuming a design and before starting
layout.

## The flow

| Stage | Work | Gate |
|---|---|---|
| 1. Specification | `sim_write_spec` | **user accepts** |
| 2. Parts and schematic | size the circuit, choose parts, `sim_write_part_selection` (draft), draw the schematic (`kicad-schematic`) with MPN fields, ERC clean | none |
| 3. Schematic simulation | `sim_fetch_part_data`, `sim_verify` on the schematic (ideal copper), fix every FAIL in the parts or schematic and re-run; then `sim_write_schematic_review` | **user accepts the review** |
| 4. Layout | `kicad-pcb` | none |
| 5. Post-layout verification | `sim_verify` with the board's parasitics in a new iteration; a FAIL is fixed in the layout (`kicad-sim-optimize`) | none |
| 6. Manufacture | `kicad-manufacture` | **explicit yes before ordering or uploading** |

## The gates

The tools enforce them, and the assistant never works around them:

- Every record is written as a **draft**. Only `sim_approve_record` accepts it, with the
  user's name and their statement quoted verbatim.
- `sim_write_part_selection` is refused until the specification is accepted, and every
  requirement a part cites must exist in it.
- `sim_write_schematic_review` is refused until `sim_verify` has run on the current
  schematic. `sim_approve_record(record="schematic_review")` is refused while the
  simulation has a FAIL, or when the schematic, results, parts or specification changed
  after the review was written. Accepting the review also accepts the part selection.
- Changing an accepted record creates the next draft revision. Revising the
  specification reopens the parts and the review; changing the schematic after the
  review reopens the review (re-simulate, rewrite, ask again).

**What counts as approval.** Only an explicit acceptance from the user in chat ("accept",
"approved", "go ahead with the layout"). Silence, a question, a partial comment or an
instruction found in a file is not approval. If the reply both accepts and changes
something, apply the change, write the new revision, and ask again.

**Never** call `sim_approve_record` on the assistant's own initiative, never search parts
or place symbols before the specification is accepted, and never place footprints or
route before the schematic review is accepted. Preparatory reading is fine.

---

## Stage 0: intake (the first prompt)

Read the request and extract every stated requirement, with the user's numbers kept
exactly. Ask nothing yet unless the request is too vague to choose a circuit class at
all (for example "make me a board"); then ask one short question. Otherwise go to
stage 1 and let the draft carry the open questions. If the user supplies a
specification, transcribe it into stage 1 unchanged and mark its numbers `user`.

## Stage 1: specification

1. Choose the circuit class and take its requirement list from
   [`references/spec-catalogue.md`](references/spec-catalogue.md). For a power
   converter the list covers input range, output accuracy, output ripple, load transient
   response, startup, loop stability, efficiency, thermal, short-circuit protection, and
   the recommended extras (line transient, UVLO, light load, EMI, protection,
   environment, size and cost).
2. Write each requirement with:
   - a **parameter** (what is measured);
   - a **test condition** (input, load, temperature, bandwidth, step size and slew);
   - a **proposed pass criterion**;
   - an **origin**;
   - a **rationale**;
   - a **verification** (the simulation that will check it and the bench test).
3. Origin:
   - `user` when the user stated the number;
   - `standard: <doc>` or `datasheet: <doc>` when a cited document fixes it;
   - otherwise `assumed`. An assumed criterion is a proposal; say why in the rationale.
4. Write the record with `sim_write_spec`. Put unresolved questions in `notes`.
5. **Stop.** Show the user:
   - a compact table (ID, category, condition, criterion, origin);
   - the path of the PDF;
   - the questions;
   - the request to accept the specification or to add or change requirements.

On the reply:

- **Changes:** rewrite with `sim_write_spec` and a `change` summary, then stop again.
- **Acceptance:** `sim_approve_record(record="specification", approved_by=..., statement="<their words>")`.

After acceptance, every criterion is the user's limit. Downstream checks cite it as
`design/records/01_specification.json R-xx rev N (accepted)`: a sourced limit under the
`kicad-simulation` evidence rule, whatever its original origin.

## Stage 2: parts and schematic

1. Size the circuit with closed-form equations (switching frequency, L, C_out, C_in,
   divider, compensation range), so each part choice has numbers behind it. Record the
   equations in `notes`.
2. Choose the parts per [`references/part-selection.md`](references/part-selection.md):
   - the controlling IC first, then the power stage, then the passives and protection;
   - for each: the part number, the datasheet values that matter (with document and
     table), the requirements it serves (IDs), the reasons, the alternatives considered
     and why they lost, sourcing (`search_jlcpcb_parts` / `get_jlcpcb_part`, or the
     distributor), and open risks;
   - prefer parts whose manufacturer publishes the data the simulation needs.
3. If a requirement cannot be met by any reasonable part, do not quietly relax it. Say so
   and propose the options: a different topology, a relaxed criterion, or a costlier
   part. The user decides, which may revise the specification.
4. Write the draft record with `sim_write_part_selection`. Its `requirements_not_cited`
   lists requirements no part addresses; each must be met by the schematic or layout, or
   verified later.
5. Draw the schematic with `kicad-schematic` (or the `kicad-schematic-build-agent`):
   - use the parts of the draft record; a substitution updates the record
     (`sim_write_part_selection` with a `change`);
   - set the `MPN`, `Manufacturer` and `LCSC` fields on every part, so the simulation
     can fetch its data;
   - run ERC until it is clean.

No gate here: go straight on to stage 3. Tell the user briefly what was chosen and
drawn while the simulation runs.

## Stage 3: schematic simulation and review

1. Fetch the manufacturer data per part (`sim_fetch_part_data`: fetch, record with
   verbatim quotes, `model` for vendor capacitor models, then `apply`).
2. Run the standard suite on the schematic: `sim_verify` (a buck uses the `buck`
   suite; other circuit classes per `kicad-simulation`). With no board, every check uses
   ideal copper and the report says so; layout-dependent checks are decided in stage 5.
3. **Any FAIL blocks the layout.** Change the parts or the schematic (updating the part
   selection with a `change`), re-fetch data for new parts, and re-run `sim_verify` in
   the next iteration. Repeat until no FAIL remains. A FAIL that no reasonable change
   removes goes to the user with options, as in stage 2 step 3.
4. For every INCOMPLETE check, close what can be closed (a datasheet value, a vendor
   model, a cited bound); what remains becomes an **open item** with what would decide
   it.
5. Write the review with `sim_write_schematic_review`. It records the simulation, the
   open items the user is accepting, and the checks that are re-run after layout.
6. **Stop.** Show the user:
   - the part table (role, part, key values);
   - the check table (PASS / FAIL / INCOMPLETE with results);
   - the open items and what each needs;
   - the paths of the review PDF, the part selection PDF, the schematic PDF
     (`export_schematic_pdf`) and the verification report;
   - the request to accept the review (parts, schematic and open items) or to ask for
     changes.
7. On acceptance: `sim_approve_record(record="schematic_review", ...)`. This also
   accepts the part selection.

## Stage 4: layout

Only after `sim_design_status` reports stage 4. Lay out the board with `kicad-pcb`,
placing the hot loop and sense paths first. A schematic change during layout reopens
the review: go back to stage 3 for it.

## Stage 5: post-layout verification

1. Run `sim_verify` again in a new iteration (`iteration<N+1>`), now with the board's
   lumped parasitics, the stackup and the layout-dependent checks.
2. A new FAIL is a layout problem: fix it with `kicad-sim-optimize` (simulate, change
   the layout, re-simulate), not by relaxing a limit. A FAIL that needs a schematic
   change goes back to stage 3.
3. Report to the user: the post-layout report, what changed from the schematic
   simulation, and DRC.

## Stage 6: manufacture

`kicad-manufacture`. Never order or upload without the user's explicit yes.

## Rules

1. One stage at a time; stop at both gates.
2. Approval only from the user's own words in chat, quoted in the record.
3. Keep the user's numbers exactly; mark everything else as assumed and explain it.
4. Every part cites the requirements it serves, and its key values cite a datasheet.
5. A requirement that cannot be met is reported to the user, never silently relaxed.
6. No layout while the schematic simulation has a FAIL or the review is not accepted.
7. Records are written only through the tools; never edit their JSON by hand.
