# PR 6: Seven-DUT Artifact Acceptance

Recorded on 2026-12-10 for [PR 6](https://github.com/XS-MLVP/ucv4xs/pull/6).
The accepted artifact snapshot is commit
`252156d24dcb77b180350f1c84aec46f65c9c3c4`, using
`public-292ba8ef6 / DefaultConfig`, XiangShan commit
`292ba8ef6aa8095595a480d08030cbfbd1947259`.

The [machine-readable acceptance record](pr6-seven-dut-acceptance-20261210.json)
contains the full output of all seven `ucv accept` commands, including all
28 artifact paths and SHA-256 values. Artifact paths in those outputs are
relative to the recorded `suite_root`. The testbench digest follows
`ucv.acceptance._tree_artifact`: the canonical digest of the sorted relative
file paths and their SHA-256 values, excluding Python/pytest caches.

## Results And Open Scope

All seven artifact gates passed. All seven semantic verdicts remain
**INCOMPLETE**. The design and verification main specs, `ucv_acceptance`
objects, task lineage, historical verdicts and OPEN items were not changed
by this reconciliation. A complete main-spec file can document unresolved
requirements; its presence does not approve their semantics.

| DUT | Artifact Gate | Semantic Verdict | Main Verification Spec |
| --- | --- | --- | --- |
| l2/arbiter | PASS | INCOMPLETE | [Arbiter](../../suites/cache/l2/docs/spec/verification/arbiter.md) |
| l2/sink_c | PASS | INCOMPLETE | [SinkC](../../suites/cache/l2/docs/spec/verification/sink_c.md) |
| l2/txdat | PASS | INCOMPLETE | [TXDAT](../../suites/cache/l2/docs/spec/verification/txdat.md) |
| l2/mmio_bridge_entry | PASS | INCOMPLETE | [MMIOBridgeEntry](../../suites/cache/l2/docs/spec/verification/mmio_bridge_entry.md) |
| l2/bus_error_unit | PASS | INCOMPLETE | [BusErrorUnit](../../suites/cache/l2/docs/spec/verification/bus_error_unit.md) |
| l2/queue | PASS | INCOMPLETE | [Queue](../../suites/cache/l2/docs/spec/verification/queue.md) |
| mbist/l2_cache_pipeline | PASS | INCOMPLETE | [L2Cache](../../suites/soc/mbist/docs/spec/verification/l2_cache_pipeline.md) |

## Three Source Differences

The historical `migrated_sha256` values are preserved. Three entries now
also carry `current_destination_sha256` and a dated `reconciliation` in
their existing unique source manifest; no second source manifest is added.

- TXDAT `tests/fixtures.py` and MMIOBridgeEntry `tests/fixtures.py`: exactly
  one trailing LF was removed before the integration commit. Appending that
  LF reconstructs each historical SHA-256 exactly. The old Git blobs were
  also located. Python statements are unchanged.
- TXDAT `tests/test_bundle.py`: the current selftest reads `port_contract.ports`
  from the repository manifest instead of the task-local CSV. The original
  CSV hash matches the manifest, and all 138 rows are identical, including
  the name/direction/width map used by the selftest. The historical full-run
  source snapshot still records the old hash. The exact intermediate file
  matching that hash was not recovered, so its exact diff is not certified.
  The current native binding selftests were rerun with seed 1: **2 PASS**.
  Their run, source identity, case names and artifact hashes are recorded
  separately; the historical 116-node run is not relabelled as a new run.

Across all seven manifests, 88 explicit destination/migration-hash entries
were checked: 85 match the historical hash and 3 match their documented
current hash. There are zero unexplained destination mismatches in that
set. SinkC and BusErrorUnit do not use that per-file migration-entry format;
the total is not a claim that every provenance field has been validated.
All 187 files in the 28 accepted artifact groups were separately compared
byte-for-byte with the accepted Git commit.

## Checks And Evidence Boundary

- `ucv check all --json`, `ucv modules check --json`, strict suite layout and
  skill/framework audits passed in the current workspace.
- The Python 3.12 asset audit passed: 7989 source files, 29 suites, 336 DUTs,
  134685 historical evidence entries and zero errors. Documentation structure
  and links were checked again after adding this record.
- Public tool tests initially produced 499 PASS, 1 FAIL and 3 ERROR because
  the default system C++ compiler did not match the Clang 18/libc++ native
  SDK. With the existing `.cache/clang18-no-lto/c++` launcher first in PATH,
  all **503 tests passed**. Both attempts and the launcher contents/hash are
  retained in the machine-readable record. No source or SDK was modified.
- The targeted native command was
  `.venv/bin/ucv run l2 --dut txdat --workers 1 --seed 1 --require-unified-baseline --output results/pr6-txdat-binding-reconciliation-20261210 -- testbenches/txdat/tests/test_bundle.py`.
- Unrelated uncommitted workspace changes are excluded from this PR update.
  Workspace-wide checks are labelled accordingly; accepted artifacts were
  additionally compared against the exact committed bytes.
- This reconciliation does not rerun seven complete DUT regressions or
  certify current full coverage. Queue's documented missing waveforms
  remain missing. Full local results are ignored Git assets; their hashes
  do not provide remote access to the results themselves.
- The separate hash audit supplements the current artifact gate. Neither
  proves independent semantic approval. The PR's bulk scope, including
  framework and baseline updates, still requires maintainer review.

For replay, run the seven `command` values under `acceptance` in the JSON
record and compare each artifact path/hash with that snapshot. Later
source changes require a new record rather than editing this dated one.
