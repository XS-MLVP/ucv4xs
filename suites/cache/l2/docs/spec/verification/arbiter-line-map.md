
# Arbiter source line map

## Source versions and mapping scope

Revision 1 traces the two Markdown documents registered by `UTProject inspect` in `provided` mode for RTL2Spec `task-000004`, template `v6.0.0`, capture `Generic`, assigned baseline `public-292ba8ef6`. The design document has 671 physical lines and SHA-256 `fa13eadbb8723596c5467506d764bb76d05236776b8bc70c528e51c35e258e0a`. The quality review has 85 physical lines and SHA-256 `456b4a41743c6a512fa37e23eb88b4a50d167710c6134920497220453830a462`. The common RTL hash is `7d7a634202288715ae15c4562b02080f73b0169d3c4013bce984dbe86d7f36af`. Pin names and widths use the registered RTL and the accepted port inventory.

The ranges below use one-based inclusive physical lines. Blank lines have no entries. Each row names the primary checkpoint from `../design/arbiter.md`. The review table after the YAML gives companion checkpoints for lines that carry multiple independent obligations. `IGNORE` records editorial or provenance material with a reason. Re-review affected lines and companion links when a source hash, requirement or checkpoint changes. All checkpoints here are plans or OPEN dispositions.

```yaml
kind: line_map
dut: arbiter
sources:
  - path: inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: Document title identifies the artifact.}
      - {start: 4, end: 4, checkpoint: IGNORE, reason: Template version metadata.}
      - {start: 6, end: 6, checkpoint: IGNORE, reason: Editorial summary heading.}
      - {start: 8, end: 8, checkpoint: CK-CAPACITY}
      - {start: 10, end: 10, checkpoint: CK-CAPACITY}
      - {start: 12, end: 12, checkpoint: CK-BIND}
      - {start: 14, end: 15, checkpoint: CK-BIND}
      - {start: 17, end: 17, checkpoint: CK-BIND}
      - {start: 19, end: 19, checkpoint: CK-PAYLOAD}
      - {start: 20, end: 20, checkpoint: CK-READY}
      - {start: 22, end: 22, checkpoint: IGNORE, reason: Generic concept heading.}
      - {start: 24, end: 24, checkpoint: CK-SELECT}
      - {start: 25, end: 25, checkpoint: CK-CAPACITY}
      - {start: 27, end: 27, checkpoint: CK-CAPACITY}
      - {start: 29, end: 30, checkpoint: CK-CAPACITY}
      - {start: 32, end: 32, checkpoint: CK-VERIFY-OPEN}
      - {start: 34, end: 34, checkpoint: CK-VERIFY-OPEN}
      - {start: 36, end: 36, checkpoint: CK-VERIFY-OPEN}
      - {start: 38, end: 38, checkpoint: CK-VERIFY-OPEN}
      - {start: 40, end: 40, checkpoint: IGNORE, reason: Document control heading.}
      - {start: 42, end: 43, checkpoint: IGNORE, reason: Document-control table column labels and separator.}
      - {start: 44, end: 51, checkpoint: IGNORE, reason: 'Module and work-item identifiers, capture and project baselines, ownership and digest locator only.'}
      - {start: 52, end: 52, checkpoint: CK-VERIFY-OPEN}
      - {start: 54, end: 54, checkpoint: IGNORE, reason: Design overview heading only.}
      - {start: 56, end: 56, checkpoint: CK-CAPACITY}
      - {start: 58, end: 58, checkpoint: CK-SELECT}
      - {start: 60, end: 60, checkpoint: CK-CAPACITY}
      - {start: 62, end: 62, checkpoint: IGNORE, reason: Editorial label for the static fact list.}
      - {start: 64, end: 65, checkpoint: IGNORE, reason: Fact table column labels and separator.}
      - {start: 66, end: 66, checkpoint: CK-BIND}
      - {start: 67, end: 68, checkpoint: CK-SELECT}
      - {start: 69, end: 69, checkpoint: CK-READY}
      - {start: 70, end: 70, checkpoint: CK-EMPTY}
      - {start: 71, end: 71, checkpoint: CK-PAYLOAD}
      - {start: 72, end: 72, checkpoint: CK-CAPACITY}
      - {start: 74, end: 74, checkpoint: CK-API}
      - {start: 76, end: 77, checkpoint: CK-API}
      - {start: 78, end: 78, checkpoint: CK-CHI-OPEN}
      - {start: 79, end: 79, checkpoint: CK-API}
      - {start: 80, end: 80, checkpoint: CK-STABILITY-OPEN}
      - {start: 82, end: 82, checkpoint: CK-ACCEPT}
      - {start: 84, end: 85, checkpoint: IGNORE, reason: Acceptance table column labels and separator.}
      - {start: 86, end: 88, checkpoint: CK-ACCEPT}
      - {start: 90, end: 90, checkpoint: CK-ACCEPT}
      - {start: 92, end: 92, checkpoint: CK-ACCEPT}
      - {start: 94, end: 94, checkpoint: CK-SELECT}
      - {start: 95, end: 95, checkpoint: CK-ACCEPT}
      - {start: 96, end: 96, checkpoint: CK-PAYLOAD}
      - {start: 97, end: 97, checkpoint: CK-ACCEPT}
      - {start: 98, end: 98, checkpoint: CK-CAPACITY}
      - {start: 100, end: 100, checkpoint: CK-BIND}
      - {start: 102, end: 103, checkpoint: IGNORE, reason: Interface table column labels and separator.}
      - {start: 104, end: 119, checkpoint: CK-ACCEPT}
      - {start: 120, end: 120, checkpoint: CK-ACCEPT}
      - {start: 122, end: 122, checkpoint: CK-PAYLOAD}
      - {start: 124, end: 124, checkpoint: CK-CAPACITY}
      - {start: 126, end: 127, checkpoint: IGNORE, reason: Resource table column labels and separator.}
      - {start: 128, end: 128, checkpoint: CK-SELECT}
      - {start: 129, end: 129, checkpoint: CK-CAPACITY}
      - {start: 131, end: 131, checkpoint: CK-CAPACITY}
      - {start: 133, end: 133, checkpoint: CK-CAPACITY}
      - {start: 135, end: 136, checkpoint: IGNORE, reason: Diagram fence and layout syntax.}
      - {start: 137, end: 137, checkpoint: CK-SELECT}
      - {start: 138, end: 138, checkpoint: CK-PAYLOAD}
      - {start: 139, end: 141, checkpoint: CK-READY}
      - {start: 142, end: 142, checkpoint: IGNORE, reason: Closing diagram fence.}
      - {start: 144, end: 144, checkpoint: IGNORE, reason: Generic section heading.}
      - {start: 146, end: 146, checkpoint: CK-SELECT}
      - {start: 148, end: 148, checkpoint: CK-SELECT}
      - {start: 150, end: 150, checkpoint: CK-SELECT}
      - {start: 152, end: 152, checkpoint: CK-SELECT}
      - {start: 154, end: 154, checkpoint: CK-SERVICE-PROBE}
      - {start: 156, end: 156, checkpoint: CK-SELECT}
      - {start: 158, end: 158, checkpoint: CK-CAPACITY}
      - {start: 160, end: 160, checkpoint: CK-FAIR-OPEN}
      - {start: 162, end: 162, checkpoint: CK-ACCEPT}
      - {start: 164, end: 164, checkpoint: CK-ACCEPT}
      - {start: 166, end: 166, checkpoint: CK-READY}
      - {start: 168, end: 168, checkpoint: CK-ACCEPT}
      - {start: 170, end: 170, checkpoint: CK-ACCEPT}
      - {start: 172, end: 172, checkpoint: CK-ACCEPT}
      - {start: 174, end: 174, checkpoint: CK-CAPACITY}
      - {start: 176, end: 176, checkpoint: IGNORE, reason: Evidence pointers for P-HANDSHAKE already traced in its behavioral sentences.}
      - {start: 178, end: 178, checkpoint: CK-PAYLOAD}
      - {start: 180, end: 180, checkpoint: CK-PAYLOAD}
      - {start: 182, end: 182, checkpoint: CK-PAYLOAD}
      - {start: 184, end: 184, checkpoint: CK-PAYLOAD}
      - {start: 186, end: 186, checkpoint: CK-PREEMPT}
      - {start: 188, end: 188, checkpoint: CK-PAYLOAD}
      - {start: 190, end: 190, checkpoint: CK-CAPACITY}
      - {start: 192, end: 192, checkpoint: CK-STABILITY-OPEN}
      - {start: 194, end: 194, checkpoint: CK-EMPTY}
      - {start: 196, end: 196, checkpoint: CK-EMPTY}
      - {start: 198, end: 198, checkpoint: CK-EMPTY}
      - {start: 200, end: 200, checkpoint: CK-EMPTY}
      - {start: 202, end: 202, checkpoint: CK-EMPTY}
      - {start: 204, end: 204, checkpoint: CK-EMPTY}
      - {start: 206, end: 206, checkpoint: CK-CAPACITY}
      - {start: 208, end: 208, checkpoint: IGNORE, reason: Evidence pointers for P-EMPTY already traced in its behavioral sentences.}
      - {start: 210, end: 210, checkpoint: IGNORE, reason: Testplan section label.}
      - {start: 212, end: 212, checkpoint: IGNORE, reason: Verification strategy heading.}
      - {start: 214, end: 214, checkpoint: CK-CONTRACT-OPEN}
      - {start: 216, end: 216, checkpoint: IGNORE, reason: Verification planning priority label.}
      - {start: 218, end: 218, checkpoint: CK-ACCEPT}
      - {start: 219, end: 219, checkpoint: CK-PREEMPT}
      - {start: 220, end: 220, checkpoint: CK-COVER}
      - {start: 222, end: 222, checkpoint: CK-API}
      - {start: 224, end: 225, checkpoint: IGNORE, reason: Sampling architecture table column labels and separator.}
      - {start: 226, end: 227, checkpoint: CK-API}
      - {start: 228, end: 228, checkpoint: CK-CONTRACT-OPEN}
      - {start: 229, end: 229, checkpoint: CK-VERIFY-OPEN}
      - {start: 231, end: 231, checkpoint: CK-BIND}
      - {start: 233, end: 233, checkpoint: IGNORE, reason: Group index heading.}
      - {start: 235, end: 235, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 237, end: 237, checkpoint: CK-API}
      - {start: 238, end: 238, checkpoint: CK-ACCEPT}
      - {start: 240, end: 240, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 242, end: 242, checkpoint: CK-SELECT}
      - {start: 243, end: 243, checkpoint: CK-PAYLOAD}
      - {start: 244, end: 244, checkpoint: CK-PREEMPT}
      - {start: 246, end: 246, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 248, end: 248, checkpoint: CK-EMPTY}
      - {start: 249, end: 249, checkpoint: CK-COVER}
      - {start: 251, end: 251, checkpoint: CK-CAPACITY}
      - {start: 253, end: 253, checkpoint: IGNORE, reason: Testplan heading.}
      - {start: 255, end: 256, checkpoint: IGNORE, reason: Testplan table column labels and separator.}
      - {start: 257, end: 257, checkpoint: CK-API}
      - {start: 258, end: 258, checkpoint: CK-SELECT}
      - {start: 259, end: 259, checkpoint: CK-ACCEPT}
      - {start: 260, end: 260, checkpoint: CK-PAYLOAD}
      - {start: 261, end: 261, checkpoint: CK-EMPTY}
      - {start: 262, end: 262, checkpoint: CK-PREEMPT}
      - {start: 263, end: 263, checkpoint: CK-COVER}
      - {start: 265, end: 265, checkpoint: CK-COVER}
      - {start: 267, end: 268, checkpoint: IGNORE, reason: Coverage table column labels and separator.}
      - {start: 269, end: 272, checkpoint: CK-COVER}
      - {start: 274, end: 274, checkpoint: CK-VERIFY-OPEN}
      - {start: 276, end: 276, checkpoint: CK-API}
      - {start: 278, end: 279, checkpoint: IGNORE, reason: Formal boundary table column labels and separator.}
      - {start: 280, end: 280, checkpoint: CK-CAPACITY}
      - {start: 281, end: 281, checkpoint: CK-CONTRACT-OPEN}
      - {start: 282, end: 282, checkpoint: CK-SERVICE-PROBE}
      - {start: 283, end: 283, checkpoint: CK-API}
      - {start: 285, end: 285, checkpoint: IGNORE, reason: Property implementation status heading.}
      - {start: 287, end: 288, checkpoint: IGNORE, reason: Property table column labels and separator.}
      - {start: 289, end: 289, checkpoint: CK-API}
      - {start: 290, end: 290, checkpoint: CK-SELECT}
      - {start: 291, end: 291, checkpoint: CK-ACCEPT}
      - {start: 292, end: 292, checkpoint: CK-PAYLOAD}
      - {start: 293, end: 293, checkpoint: CK-EMPTY}
      - {start: 294, end: 294, checkpoint: CK-PREEMPT}
      - {start: 295, end: 295, checkpoint: CK-COVER}
      - {start: 297, end: 297, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 299, end: 299, checkpoint: CK-API}
      - {start: 301, end: 301, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 303, end: 303, checkpoint: CK-ACCEPT}
      - {start: 305, end: 305, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 307, end: 307, checkpoint: CK-COVER}
      - {start: 309, end: 309, checkpoint: CK-VERIFY-OPEN}
      - {start: 311, end: 311, checkpoint: IGNORE, reason: Open item table heading.}
      - {start: 313, end: 314, checkpoint: IGNORE, reason: Open item table column labels and separator.}
      - {start: 315, end: 315, checkpoint: CK-CHI-OPEN}
      - {start: 316, end: 316, checkpoint: CK-FAIR-OPEN}
      - {start: 317, end: 317, checkpoint: CK-STABILITY-OPEN}
      - {start: 318, end: 318, checkpoint: CK-CONTRACT-OPEN}
      - {start: 319, end: 319, checkpoint: CK-VERIFY-OPEN}
      - {start: 321, end: 321, checkpoint: CK-VERIFY-OPEN}
      - {start: 323, end: 324, checkpoint: IGNORE, reason: Sign-off table column labels and separator.}
      - {start: 325, end: 325, checkpoint: CK-BIND}
      - {start: 326, end: 329, checkpoint: CK-VERIFY-OPEN}
      - {start: 331, end: 331, checkpoint: CK-BIND}
      - {start: 333, end: 333, checkpoint: CK-BIND}
      - {start: 335, end: 336, checkpoint: IGNORE, reason: Port table column labels and separator.}
      - {start: 337, end: 432, checkpoint: CK-BIND}
      - {start: 433, end: 528, checkpoint: CK-BIND}
      - {start: 529, end: 540, checkpoint: CK-BIND}
      - {start: 542, end: 542, checkpoint: CK-CAPACITY}
      - {start: 544, end: 544, checkpoint: CK-BIND}
      - {start: 546, end: 547, checkpoint: IGNORE, reason: Parameter table column labels and separator.}
      - {start: 548, end: 549, checkpoint: CK-BIND}
      - {start: 551, end: 551, checkpoint: CK-CAPACITY}
      - {start: 553, end: 553, checkpoint: CK-CAPACITY}
      - {start: 555, end: 556, checkpoint: IGNORE, reason: Empty state table column labels and separator.}
      - {start: 558, end: 558, checkpoint: CK-CAPACITY}
      - {start: 560, end: 560, checkpoint: IGNORE, reason: Provenance appendix heading.}
      - {start: 562, end: 562, checkpoint: IGNORE, reason: Document-control heading.}
      - {start: 564, end: 575, checkpoint: IGNORE, reason: Capture version and document-control metadata.}
      - {start: 577, end: 578, checkpoint: IGNORE, reason: Scope table column labels and separator.}
      - {start: 579, end: 579, checkpoint: CK-CAPACITY}
      - {start: 580, end: 580, checkpoint: CK-CONTRACT-OPEN}
      - {start: 581, end: 581, checkpoint: CK-VERIFY-OPEN}
      - {start: 582, end: 582, checkpoint: CK-CAPACITY}
      - {start: 584, end: 584, checkpoint: IGNORE, reason: Evidence catalog heading.}
      - {start: 586, end: 587, checkpoint: IGNORE, reason: Evidence table column labels and separator.}
      - {start: 588, end: 588, checkpoint: CK-BIND}
      - {start: 589, end: 589, checkpoint: CK-READY}
      - {start: 590, end: 590, checkpoint: CK-PAYLOAD}
      - {start: 591, end: 595, checkpoint: IGNORE, reason: Source provenance catalog for contextual inputs.}
      - {start: 597, end: 599, checkpoint: IGNORE, reason: Document change history only.}
      - {start: 601, end: 601, checkpoint: IGNORE, reason: Traceability appendix heading.}
      - {start: 603, end: 603, checkpoint: IGNORE, reason: Functional group index heading.}
      - {start: 605, end: 606, checkpoint: IGNORE, reason: Traceability table column labels and separator.}
      - {start: 607, end: 607, checkpoint: CK-API}
      - {start: 608, end: 608, checkpoint: CK-SELECT}
      - {start: 609, end: 609, checkpoint: CK-ACCEPT}
      - {start: 610, end: 610, checkpoint: CK-PAYLOAD}
      - {start: 611, end: 611, checkpoint: CK-EMPTY}
      - {start: 612, end: 612, checkpoint: CK-PREEMPT}
      - {start: 613, end: 613, checkpoint: CK-COVER}
      - {start: 615, end: 615, checkpoint: IGNORE, reason: Checkpoint index heading.}
      - {start: 617, end: 618, checkpoint: IGNORE, reason: Checkpoint table column labels and separator.}
      - {start: 619, end: 619, checkpoint: CK-API}
      - {start: 620, end: 620, checkpoint: CK-SELECT}
      - {start: 621, end: 621, checkpoint: CK-ACCEPT}
      - {start: 622, end: 622, checkpoint: CK-PAYLOAD}
      - {start: 623, end: 623, checkpoint: CK-EMPTY}
      - {start: 624, end: 624, checkpoint: CK-PREEMPT}
      - {start: 625, end: 625, checkpoint: CK-COVER}
      - {start: 627, end: 627, checkpoint: IGNORE, reason: Scenario appendix heading.}
      - {start: 629, end: 629, checkpoint: CK-PAYLOAD}
      - {start: 631, end: 632, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 633, end: 633, checkpoint: CK-ACCEPT}
      - {start: 635, end: 635, checkpoint: CK-API}
      - {start: 637, end: 638, checkpoint: CK-ACCEPT}
      - {start: 640, end: 640, checkpoint: CK-COVER}
      - {start: 642, end: 642, checkpoint: CK-PREEMPT}
      - {start: 644, end: 645, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 646, end: 646, checkpoint: CK-PREEMPT}
      - {start: 648, end: 648, checkpoint: CK-API}
      - {start: 650, end: 650, checkpoint: CK-PREEMPT}
      - {start: 651, end: 651, checkpoint: CK-ACCEPT}
      - {start: 653, end: 653, checkpoint: CK-COVER}
      - {start: 655, end: 655, checkpoint: CK-EMPTY}
      - {start: 657, end: 658, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 659, end: 659, checkpoint: CK-EMPTY}
      - {start: 661, end: 661, checkpoint: CK-EMPTY}
      - {start: 663, end: 663, checkpoint: CK-PAYLOAD}
      - {start: 665, end: 666, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 667, end: 667, checkpoint: CK-PAYLOAD}
      - {start: 669, end: 669, checkpoint: CK-PAYLOAD}
      - {start: 671, end: 671, checkpoint: IGNORE, reason: Machine-readable capture metadata.}
  - path: inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: Review document title.}
      - {start: 4, end: 4, checkpoint: IGNORE, reason: Input baseline heading.}
      - {start: 6, end: 7, checkpoint: IGNORE, reason: Capture and project version metadata.}
      - {start: 8, end: 8, checkpoint: CK-BIND}
      - {start: 10, end: 10, checkpoint: IGNORE, reason: Review findings heading.}
      - {start: 12, end: 13, checkpoint: IGNORE, reason: Findings table column labels and separator.}
      - {start: 14, end: 14, checkpoint: CK-SELECT}
      - {start: 15, end: 15, checkpoint: CK-ACCEPT}
      - {start: 16, end: 16, checkpoint: CK-PAYLOAD}
      - {start: 17, end: 17, checkpoint: CK-EMPTY}
      - {start: 19, end: 19, checkpoint: IGNORE, reason: Structural statistics heading.}
      - {start: 21, end: 22, checkpoint: IGNORE, reason: Structural statistics table column labels and separator.}
      - {start: 23, end: 23, checkpoint: IGNORE, reason: Count and names of the four behavior records already mapped in the findings.}
      - {start: 24, end: 25, checkpoint: CK-VERIFY-OPEN}
      - {start: 26, end: 26, checkpoint: IGNORE, reason: Counts the five unresolved entries individually mapped at Q32 through Q36.}
      - {start: 28, end: 28, checkpoint: IGNORE, reason: Open item table heading.}
      - {start: 30, end: 31, checkpoint: IGNORE, reason: Open item table column labels and separator.}
      - {start: 32, end: 32, checkpoint: CK-CHI-OPEN}
      - {start: 33, end: 33, checkpoint: CK-FAIR-OPEN}
      - {start: 34, end: 34, checkpoint: CK-STABILITY-OPEN}
      - {start: 35, end: 35, checkpoint: CK-CONTRACT-OPEN}
      - {start: 36, end: 36, checkpoint: CK-VERIFY-OPEN}
      - {start: 38, end: 38, checkpoint: CK-VERIFY-OPEN}
      - {start: 40, end: 40, checkpoint: CK-VERIFY-OPEN}
      - {start: 42, end: 43, checkpoint: IGNORE, reason: Unrun activities table column labels and separator.}
      - {start: 44, end: 48, checkpoint: CK-VERIFY-OPEN}
      - {start: 49, end: 49, checkpoint: CK-COVER}
      - {start: 51, end: 51, checkpoint: CK-VERIFY-OPEN}
      - {start: 53, end: 53, checkpoint: CK-VERIFY-OPEN}
      - {start: 55, end: 55, checkpoint: IGNORE, reason: Machine delimiter for provenance references.}
      - {start: 57, end: 57, checkpoint: IGNORE, reason: Provenance appendix heading.}
      - {start: 59, end: 59, checkpoint: IGNORE, reason: Evidence indexing instructions.}
      - {start: 61, end: 67, checkpoint: IGNORE, reason: Context source paths and digests.}
      - {start: 69, end: 69, checkpoint: IGNORE, reason: Machine delimiter for provenance references.}
      - {start: 71, end: 71, checkpoint: IGNORE, reason: Machine-readable capture metadata.}
      - {start: 73, end: 73, checkpoint: IGNORE, reason: Machine delimiter for document acceptance report.}
      - {start: 75, end: 75, checkpoint: IGNORE, reason: Document acceptance heading.}
      - {start: 77, end: 77, checkpoint: CK-VERIFY-OPEN}
      - {start: 79, end: 80, checkpoint: IGNORE, reason: Document acceptance table column labels and separator.}
      - {start: 81, end: 81, checkpoint: CK-BIND}
      - {start: 82, end: 83, checkpoint: CK-VERIFY-OPEN}
      - {start: 85, end: 85, checkpoint: IGNORE, reason: Closing document acceptance delimiter.}
```

## Review of lines with multiple obligations

`D` refers to the design source and `Q` to the quality review, using their physical line numbers and hashes above. These links supplement the primary checkpoint in each mapping row.

| Source lines | Obligations and checkpoint review |
|---|---|
| D10, D25, D29–30, D58, D60 | `CK-BIND` checks 16-to-1 interface shape. `CK-SELECT`, `CK-READY`, `CK-ACCEPT` and `CK-PAYLOAD` distinguish priority, ready propagation, one shared acceptance and bit preservation. `CK-CAPACITY` covers history independence, lack of storage and zero register cycles after settling. |
| D14–20, D104–120, D137–141, D333 | All 16 logical producers and the one consumer have defined pin directions under `CK-BIND`. `CK-API` checks held offers and valid-qualified consumption. `CK-READY` and `CK-ACCEPT` distinguish any lane ready from its valid-gated accept. D104 and D119 pin highest and lowest priority for `CK-SELECT`. D120 also calls for valid reduction, global backpressure and the unresolved outlet hold under `CK-SELECT`, `CK-READY` and `CK-STABILITY-OPEN`. Actual wiring needs `CK-CONTRACT-OPEN`. |
| D34, D38, D66–72 | `CK-VERIFY-OPEN` tracks unrun activities. The source static facts split into exact bindings, valid reduction, selection, prefix ready, empty raw bits, full payload and structural capacity. See `CK-BIND`, `CK-SELECT`, `CK-READY`, `CK-EMPTY`, `CK-PAYLOAD`, `CK-CAPACITY`. D38 also points to `CK-CHI-OPEN` and `CK-FAIR-OPEN`. |
| D76–80, D214, D226–229, D280–283, D289, D299 | `CK-API` checks the provisional settled sampling, producer hold and consumer behavior. `CK-CHI-OPEN` tracks production legality. `CK-CONTRACT-OPEN` tracks independent oracle, actual capture and X/Z. `CK-PREEMPT` retains an unrestricted arrival control even if a separate integration case applies `CK-STABILITY-OPEN`. `CK-VERIFY-OPEN` tracks clockless combinational properties, harness sampling of history properties, pin-facing bindings, review of assumptions for DUT outputs and formal evidence. |
| D86–90, D94–98, D128–129, D133 | `CK-ACCEPT` compares same-sample ingress set and egress handshake and the offered identity, including zero accepts in stalls. `CK-READY` checks every lane, `CK-PAYLOAD` compares valid raw fields during backpressure and `CK-SELECT` checks current nonrotating priority. `CK-CAPACITY` checks visible retention or delay with a ready-high idle tail and uses the source structure for zero storage and absence of reset or completion pins. D133 adds `CK-PREEMPT` and `CK-STABILITY-OPEN`. External timing and reset isolation remain owner evidence. |
| D148–160, D282, Q14, Q33 | `CK-SELECT` covers the nonempty minimum index and valid reduction under both ready values and independent of histories. `CK-EMPTY` handles empty. `CK-CAPACITY` handles absence of configuration or retained winner. `CK-SERVICE-PROBE` distinguishes fixed priority from rotation during a finite replenishment window. `CK-FAIR-OPEN` requires the owner policy, traffic assumptions and any service bound. |
| D164–174, D259, D291, D609, D621, Q15 | `CK-READY` checks the prefix rule on all 16 lanes, including lane 0 and invalid ready-high lanes. `CK-ACCEPT` separately compares cardinality, exact lane and egress event using the same input-derived expected offer. `CK-EMPTY` and `CK-CAPACITY` cover empty and absence of state or residual response. The exhaustive mask sweep is independent settled observation. History completion uses a finite drain with tracked offers. |
| D122, D180–192, D251, D260, D292, D667–669, Q16, Q32, Q34 | `CK-PAYLOAD` checks all ten fields at their full widths, including raw stalled visibility and error sidebands. `CK-PREEMPT` compares separate stall snapshots and then checks release and the displaced offer's terminal accept with `CK-ACCEPT`. `CK-CAPACITY` covers absent leaf retry, reset and recovery. `CK-CHI-OPEN` and `CK-STABILITY-OPEN` respectively track unresolved semantic rules and irrevocable hold. |
| D196–206, D261, D293, D558, D659–661, Q17 | `CK-EMPTY` observes lane-15 bits while egress valid stays low, at both ready values. `CK-READY` and `CK-ACCEPT` check the entire ready vector and zero accepts. `CK-SELECT` checks immediate reselection on re-entry. `CK-CAPACITY` addresses zero storage, external reset influence only through drives and absent recovery or configuration. `CK-COVER` qualifies empty transitions by masks. D558 also retains CHI encoding under `CK-CHI-OPEN`. |
| D257–263, D269–272, D289–295, D303, D307 | The source combines ready and accepts under one CK label. The local `CK-READY` and `CK-ACCEPT` split preserves both. D303 additionally checks `CK-SELECT` for validity and priority, `CK-PAYLOAD` for all valid fields, `CK-EMPTY` for all three empty outputs and `CK-PREEMPT` across two stall samples. `CK-COVER` preserves the required crosses and separate event gates. Formal implementation and proof remain under `CK-VERIFY-OPEN`. |
| D315–319, D325–329, D579–582, Q32–38, Q44–49, Q53, Q77–83 | Preserve the five OPEN dispositions and closure owners under the corresponding OPEN checkpoints. `CK-BIND` records the distinction between the source static mapping and later native bindings. `CK-COVER` records distinct empty and stalled samples. Hold, timing and other parent effects stay under their integration owners. |
| D588–590 | `CK-BIND` uses exact port widths and directions. `CK-SELECT`, `CK-READY` and `CK-CAPACITY` trace valid reduction, prefix ready and no retained arbitration state. `CK-PAYLOAD` and `CK-EMPTY` cover the common mux policy and lane-15 fallback. |
| D633–640, D646–653, D659–661, D667–669 | Normal cases need `CK-API`, `CK-SELECT`, `CK-ACCEPT`, `CK-PAYLOAD`, `CK-CAPACITY` and qualified `CK-COVER`. Boundary cases add `CK-READY` and `CK-PREEMPT`. The stall pair contributes coverage before any release, and history termination requires the correct release and drain. Empty cases add `CK-EMPTY` and use the empty mask. Error cases use `CK-PAYLOAD`, `CK-COVER`, `CK-CAPACITY` and `CK-CHI-OPEN` for widths, sample eligibility, absent retry and unresolved system effects. |

The following links make additional compound clauses explicit.

| Source lines | Companion obligations |
|---|---|
| D19–20, D58, D70, D90, D95–98 | In addition to the primary checkpoint, `CK-SELECT` covers egress valid and current winner, `CK-ACCEPT` covers the valid-gated shared transfer, and `CK-API` covers the producer hold in D95. `CK-EMPTY` covers the valid drop in D98. Its live-input forwarding during external reset is a leaf structural observation under `CK-CAPACITY`. Parent reset isolation still needs integration evidence under `CK-CONTRACT-OPEN`. |
| D137–138, D150–154, D182–188 | `CK-PAYLOAD` covers complete same-lane forwarding. `CK-SELECT` covers valid reduction and ready independence. `CK-CAPACITY` covers zero-cycle settling and no retention. `CK-API` supplies the held-offer precondition for `CK-PREEMPT`. `CK-FAIR-OPEN` retains the unresolved service contract and `CK-STABILITY-OPEN` the conditional outlet hold. |
| D214, D218–219, D262, D269–272, D303 | `CK-CONTRACT-OPEN` tracks approval of the input-derived characterization policy and controls. Use `CK-SELECT`, `CK-READY`, `CK-ACCEPT` and `CK-PAYLOAD` on their applicable samples. D219 and D271 also use `CK-EMPTY`. D262 requires `CK-ACCEPT` after the stalled pair, while `CK-COVER` assigns stall-pair credit at the stalled observations. D272 also needs the `CK-CHI-OPEN` legality disposition. |
| D333, D548–551, D558, D579–582, D588 | Exact fixed pin shape and field widths go to `CK-BIND`. `CK-CAPACITY` addresses absent runtime configuration, storage, reset and separate response. `CK-API` covers provisional producer/consumer assumptions in D333. `CK-STABILITY-OPEN` and `CK-VERIFY-OPEN` track excluded parent hold and timing at D579. D580 separates the sole leaf closure from contextual assignment and baseline evidence. D581 retains the evidence gap and absent leaf recovery operation separately. |
| Q8, Q14–17, Q24–25, Q38, Q49 | Q8 identifies the static pin, control and mux review scope. `CK-SELECT`, `CK-READY` and `CK-PAYLOAD` carry its behavioral trace, while `CK-VERIFY-OPEN` retains the execution gap. Q16 needs `CK-COVER` for stall sampling and `CK-ACCEPT` for the separate release. Q24–25 identify source assignment evidence and its proof limits. Q38 also retains the parent, physical and four-state limits under `CK-CONTRACT-OPEN` and `CK-VERIFY-OPEN`. Q49 plans distinct checked stall and empty samples without requiring a transfer. |

The substantive additions are `ARB-ENV` for the previously prose-only harness obligation, `CK-BIND` for native observability of the source port declarations, and separate ready, accepted-identity and completion comparisons. Later scenario planning needs to retain the standalone mask sweep, paired characterization controls and explicit dispositions for the five OPENs. The independent oracle, integration observations and execution evidence remain pending.
