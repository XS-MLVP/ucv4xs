"""Position-independent ECC comparisons for the accepted leaf experiment."""

from collections import Counter
from dataclasses import replace

import pytest

from .mbist_history import MbistHistory, command
from suites.cache.l2.testbenches.data_storage.model import LINE_BITS, RAW_BITS, SLICE_BITS, SLICE_MASK
from .scenario_history import local_address, row, segment_of
from .test_data_storage_api import _read, _write


_BASIS = (
    "docs/spec/design/data_storage.md P-ECC-CODE-RULE/P-ECC (inferred), "
    "docs/spec/verification/data_storage.md S-ECC-LEAF-AGGREGATION, "
    "and systematic extended Hamming mathematics"
)
_CHECK = "C-ECC-FAULT"


@pytest.mark.scenario("S-ECC-LEAF-AGGREGATION")
async def test_ecc_leaf_error_aggregation_and_raw_payload(data_storage_env, data_storage_reference_model):
    history = MbistHistory(data_storage_env, data_storage_reference_model)
    target = _write("ecc-clean-write", 2, 310, 0)
    guard = row("ecc-other-bank-write", 2, 311, 0x155)
    slice_index = 1
    lane_shift = segment_of(slice_index) * SLICE_BITS
    other_lanes = ((1 << LINE_BITS) - 1) ^ (SLICE_MASK << lane_shift)
    address = local_address(target)
    # Generate the entire test domain and expected multiset before any DUT samples.
    single_words = tuple(1 << index for index in range(RAW_BITS))
    double_word = (1 << 0) | (1 << (RAW_BITS - 1))
    expected_singles = Counter({1 << index: 1 for index in range(SLICE_BITS)})
    expected_singles[0] = RAW_BITS - SLICE_BITS

    await history.step()
    await history.step(target)
    written = history.last.rising
    history.compare(written, (0,) * 4,
                    tuple(leaf.latched_word for leaf in written.fabric.slices[:4]),
                    target.uid, _CHECK, _BASIS)
    await history.step()
    await history.initialize(guard)
    await history.verify_rows("ecc-before", target, guard)
    await history.step()  # Retire the last ordinary R+2 capture before MBIST.

    async def probe(uid, raw, *, error, maximum_weight):
        write = command(f"{uid}-raw", slice_index, address, write=True, data=raw)
        await history.single(write, (slice_index,))
        # The isolated command records the actual full-word commit and then ACK
        # low, expired direction and no access before ordinary traffic resumes.
        await history.verify_rows(f"{uid}-guard", guard)
        await history.step(_read(uid, target))
        request_edge = history.last.rising
        history.compare(request_edge, raw, request_edge.fabric.slices[slice_index].latched_word,
                        uid, _CHECK, _BASIS)
        response = await history.step(
            read_checkpoint=_CHECK, diagnostic_response=(0, error),
            payload_mask=other_lanes, diagnostic_basis=_BASIS,
        )
        response_edge = history.last.rising
        payload = (response.payload >> lane_shift) & SLICE_MASK
        history.compare(response_edge, True, payload.bit_count() <= maximum_weight,
                        uid, _CHECK, _BASIS)
        await history.step()  # Compare the immediate empty window and drain R+2.
        return payload

    # A zero raw write controls for MBIST takeover and withdrawal themselves.
    await probe("ecc-probe-zero", 0, error=False, maximum_weight=0)
    singles = Counter()
    for index, raw in enumerate(single_words):
        payload = await probe(f"ecc-single-{index:03}", raw, error=True, maximum_weight=1)
        singles[payload] += 1
    history.compare(history.last.rising, dict(expected_singles), dict(singles),
                    "ecc-all-single-positions", _CHECK, _BASIS)

    # Two distinct positions always have even parity and nonzero syndrome.
    await probe("ecc-double", double_word, error=True, maximum_weight=2)
    rewrite = replace(target, uid="ecc-clean-rewrite")
    await history.initialize(rewrite)
    await history.verify_rows("ecc-after", rewrite, guard)
    await history.finish()
    print(f"checked {len(single_words)} single-position raw writes, one double and clean controls")
