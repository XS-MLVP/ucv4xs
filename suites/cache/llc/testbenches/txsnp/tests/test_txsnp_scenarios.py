"""Leaf-port probes for the active TXSNP verification scenarios.

The vectors use width-checked two-state inputs for structural characterization.
CHI legality, production reachability, and integration obligations remain OPEN
in docs/spec/verification/txsnp.md.

Freeze each full request, expected output, and ordinal before driving. Use
TXSNPRequest.port_probe and the registered env fixture. For each vector, call
submit_port_probe with its checkpoint and then sample once after the first
stable combinational evaluation, before driving another vector. Read
leaf_permitted before compare when checking permission. Compare the ordinal,
all 12 input values, and all 10 outputs against the frozen plan. Finish with
the planned snapshot count and reconcile one matched comparison per ordinal.
"""

import os
from dataclasses import asdict, replace
from itertools import product
from random import Random

import pytest

from suites.cache.llc.testbenches.txsnp.model import REFERENCE_PLAN, TXSNPPlan
from suites.cache.llc.testbenches.txsnp.transactions import TXSNPRequest


# Reuse the literal ready/A pair from model.py. Changes below have paired
# structural answers from the scenario contract in docs/spec/verification/txsnp.md.
_BASE = REFERENCE_PLAN.samples[2]
_QUADRANTS = ((0, 0), (0, 1), (1, 0), (1, 1))


def _vector(inputs, outputs):
    probe = TXSNPRequest.port_probe(**(asdict(_BASE.request) | inputs))
    return probe, replace(_BASE.expected, **outputs)


def _run_plan(env, checkpoint, vectors, expected_count):
    plan = TXSNPPlan.freeze(vectors)
    assert plan.expected_count == expected_count
    expected_permissions = [
        (phase.ordinal, phase.request.txn_id)
        for phase in plan.samples
        if phase.expected_permission
    ]

    snapshots = []
    permissions = []
    for phase in plan.samples:
        submitted = env.submit_port_probe(
            phase.probe, phase.expected, checkpoints=(checkpoint,),
        )
        snapshot = env.sample()
        permitted = env.leaf_permitted
        compared = env.compare()

        assert submitted == snapshot.ordinal == phase.ordinal
        assert snapshot.request == phase.request
        assert compared.snapshot == snapshot
        upstream = bool(snapshot.request.task_valid and snapshot.output.task_ready)
        downstream = bool(snapshot.output.snoop_valid and snapshot.request.snoop_ready)
        assert upstream == downstream == permitted == phase.expected_permission, (
            f"TXSNP vector {phase.ordinal}: upstream={upstream}, downstream={downstream}, "
            f"leaf={permitted}, expected={phase.expected_permission}"
        )
        if permitted:
            permissions.append((snapshot.ordinal, snapshot.output.txn_id))
        snapshots.append(snapshot)

    assert permissions == expected_permissions
    counts = env.finish(expected_count=expected_count)
    assert (counts.offered, counts.sampled, counts.compared, counts.matched) == (
        expected_count,
    ) * 4
    assert counts.permission_snapshots == len(expected_permissions)
    print(f"{checkpoint}: {counts!r}, permission ordinals={plan.permission_ordinals}")
    return snapshots


def _handoff_vectors():
    for ready, valid in _QUADRANTS:
        for txn_id, mask in ((0x135, 1), (0xA36, 0)):
            yield _vector(
                dict(snoop_ready=ready, task_valid=valid, txn_id=txn_id, target_mask=mask),
                dict(task_ready=ready, snoop_valid=valid, txn_id=txn_id, target_mask=mask),
            )


def _identity_vectors(field, baseline, width):
    for identity in (baseline, 0, *(1 << bit for bit in range(width)), (1 << width) - 1):
        values = {field: identity}
        yield _vector(values, values)


def _opcode_vectors(pairs):
    for input_opcode, output_opcode in pairs:
        yield _vector(dict(chi_opcode=input_opcode), dict(opcode=output_opcode))


def _check_opcode_pair(env, changed_opcode, bit_delta):
    first, second = _run_plan(
        env, "C-TXSNP-OPCODE", _opcode_vectors(((0x15, 0x15), (changed_opcode, 0x15))), 2,
    )
    assert first.request.chi_opcode ^ second.request.chi_opcode == bit_delta
    assert first.output.opcode == second.output.opcode == 0x15


def _address_vector(tag, set_index, bank, address):
    return _vector(dict(tag=tag, set_index=set_index, bank=bank), dict(address=address))


def _address_vectors():
    yield _address_vector(0, 0, 0, 0)
    # Place each single-hot value at the weight of its encoded address segment.
    for bit in range(27):
        tag = 1 << bit
        yield _address_vector(tag, 0, 0, tag * 0x40000)
    for bit in range(13):
        set_index = 1 << bit
        yield _address_vector(0, set_index, 0, set_index * 0x20)
    for bit in range(2):
        bank = 1 << bit
        yield _address_vector(0, 0, bank, bank * 0x8)
    yield _address_vector(0x7FF_FFFF, 0, 0, 0x1FFF_FFFC_0000)
    yield _address_vector(0, 0x1FFF, 0, 0x3FFE0)
    yield _address_vector(0, 0, 3, 0x18)
    yield _address_vector(0x7FF_FFFF, 0x1FFF, 3, 0x1FFF_FFFF_FFF8)
    yield _address_vector(0x0123456, 0x1555, 2, 0x48D15AAAB0)
    yield _address_vector(0x0400001, 0x0801, 1, 0x10000050028)


def _control_vectors(control_pairs):
    for (ready, valid), opcode, (do_not_go_to_sd, ret_to_src) in product(
        _QUADRANTS, (0x01, 0x12), control_pairs,
    ):
        controls = dict(do_not_go_to_sd=do_not_go_to_sd, ret_to_src=ret_to_src)
        yield _vector(
            dict(snoop_ready=ready, task_valid=valid, chi_opcode=opcode, **controls),
            dict(task_ready=ready, snoop_valid=valid, opcode=opcode, **controls),
        )


@pytest.mark.scenario("S-TXSNP-READY-QUADRANTS")
def test_ready_quadrants(txsnp_env):
    """Check the upstream ready projection at C-TXSNP-READY.

    Drive all four (snoop_ready, task_valid) pairs in 00, 01, 10, 11 order.
    In each pair use two fixed payloads with distinct transaction IDs and
    opposite masks. Freeze task_ready as 0, 0, 1, 1 across the pairs for each
    payload. The 01 and 10 pairs distinguish ready from valid and expose
    unintended gating. Compare ready and the complete stable observation for
    each of the eight submissions, then finish with eight matched ordinals.
    """
    _run_plan(txsnp_env, "C-TXSNP-READY", _handoff_vectors(), 8)


@pytest.mark.scenario("S-TXSNP-VALID-QUADRANTS")
def test_valid_quadrants(txsnp_env):
    """Check downstream valid and both permission predicates at C-TXSNP-VALID.

    Drive (snoop_ready, task_valid) as 00, 01, 10, 11 with two fixed payloads
    having distinct transaction IDs and opposite masks in each pair. Freeze
    snoop_valid as 0, 1, 0, 1 across the pairs for each payload. At each stable
    snapshot compare the upstream and downstream valid/ready conjunctions to
    the planned permission, which is true only in 11. Finish with eight
    matched ordinals and exactly two permission snapshots at the 11 ordinals.
    """
    snapshots = _run_plan(txsnp_env, "C-TXSNP-VALID", _handoff_vectors(), 8)
    permitted = [
        (snapshot.ordinal, snapshot.output.txn_id)
        for snapshot in snapshots
        if snapshot.permitted
    ]
    assert permitted == [(7, 0x135), (8, 0xA36)]


@pytest.mark.scenario("S-TXSNP-TXNID")
def test_current_txn_id(txsnp_env):
    """Check all 12 current transaction ID bits at C-TXSNP-TXNID.

    Hold snoop_ready and task_valid high. Vary txn_id through 0x135, zero,
    each of its 12 one-hot patterns, and 0xfff. Freeze the expected current
    ID from each vector and keep fwd_nid=0x2a6 and fwd_txn_id=0xc59. Compare
    all three full-width identities in each stable snapshot to distinguish
    a missing bit, stale value, or role swap. Finish with 15 matched ordinals.
    """
    _run_plan(txsnp_env, "C-TXSNP-TXNID", _identity_vectors("txn_id", 0x135, 12), 15)


@pytest.mark.scenario("S-TXSNP-FWDNID")
def test_forward_node_id(txsnp_env):
    """Check all 11 forwarding node ID bits at C-TXSNP-FWDNID.

    Hold snoop_ready and task_valid high. Vary fwd_nid through 0x2a6, zero,
    each of its 11 one-hot patterns, and 0x7ff. Freeze the expected node ID
    from each vector and keep txn_id=0x135 and fwd_txn_id=0xc59. Compare all
    three full-width identities in each stable snapshot so node changes and
    transaction changes are distinguishable. Finish with 14 matched ordinals.
    """
    _run_plan(txsnp_env, "C-TXSNP-FWDNID", _identity_vectors("fwd_nid", 0x2A6, 11), 14)


@pytest.mark.scenario("S-TXSNP-FWDTXNID")
def test_forward_txn_id(txsnp_env):
    """Check all 12 forwarding transaction ID bits at C-TXSNP-FWDTXNID.

    Hold snoop_ready and task_valid high. Vary fwd_txn_id through 0xc59, zero,
    each of its 12 one-hot patterns, and 0xfff. Freeze the expected forwarding
    transaction ID from each vector and keep txn_id=0x135 and fwd_nid=0x2a6.
    Compare all three full-width identities in each stable snapshot to catch
    truncation or swapped transaction roles. Finish with 15 matched ordinals.
    """
    _run_plan(
        txsnp_env, "C-TXSNP-FWDTXNID", _identity_vectors("fwd_txn_id", 0xC59, 12), 15,
    )


@pytest.mark.scenario("S-TXSNP-OPCODE-LOW")
def test_opcode_low_bits(txsnp_env):
    """Check the five low opcode bits at C-TXSNP-OPCODE.

    Hold snoop_ready and task_valid high, and keep the opcode's two high bits
    and other fields fixed. Drive chi_opcode as 0x00, 0x01, 0x02, 0x04, 0x08,
    0x10, 0x15, 0x1f with the same literal five-bit outputs as expected.
    Read back all seven input bits and compare all five output bits in each
    stable snapshot. Finish with eight matched ordinals.
    """
    pairs = (
        (0x00, 0x00), (0x01, 0x01), (0x02, 0x02), (0x04, 0x04),
        (0x08, 0x08), (0x10, 0x10), (0x15, 0x15), (0x1F, 0x1F),
    )
    _run_plan(txsnp_env, "C-TXSNP-OPCODE", _opcode_vectors(pairs), 8)


@pytest.mark.scenario("S-TXSNP-OPCODE-HIGH5")
def test_opcode_ignores_bit_five(txsnp_env):
    """Isolate input opcode bit 5 at C-TXSNP-OPCODE.

    Hold snoop_ready and task_valid high. Submit 0x15 followed by 0x35 with
    every other input fixed. Verify the stable seven-bit readbacks differ by
    XOR 0x20 and compare both five-bit outputs to the fixed answer 0x15.
    Finish with two matched ordinals and the paired invariance check.
    """
    _check_opcode_pair(txsnp_env, changed_opcode=0x35, bit_delta=0x20)


@pytest.mark.scenario("S-TXSNP-OPCODE-HIGH6")
def test_opcode_ignores_bit_six(txsnp_env):
    """Isolate input opcode bit 6 at C-TXSNP-OPCODE.

    Hold snoop_ready and task_valid high. Submit 0x15 followed by 0x55 with
    every other input fixed. Verify the stable seven-bit readbacks differ by
    XOR 0x40 and compare both five-bit outputs to the fixed answer 0x15.
    Finish with two matched ordinals and the paired invariance check.
    """
    _check_opcode_pair(txsnp_env, changed_opcode=0x55, bit_delta=0x40)


@pytest.mark.scenario("S-TXSNP-ADDR")
def test_address_segments(txsnp_env):
    """Check the 45-bit leaf address encoding at C-TXSNP-ADDR.

    Hold snoop_ready and task_valid high. Start with tag, set_index, and bank
    all zero. Drive each of their 27, 13, and 2 bits alone. Then drive each
    component at its maximum in isolation and all three at maximum together.
    Include the asymmetric triples (0x0123456, 0x1555, 2) and
    (0x0400001, 0x0801, 1), with hand-calculated answers 0x48d15aaab0 and
    0x10000050028. Use the planned bit weights to form the other expected
    integers before driving. The bank, set, and tag bases are 0x8, 0x20,
    and 0x40000. Compare the full address and its segments [44:18], [17:5],
    [4:3], and [2:0]=0 in each stable snapshot. Finish with 49 matched ordinals.
    """
    snapshots = _run_plan(txsnp_env, "C-TXSNP-ADDR", _address_vectors(), 49)
    for snapshot in snapshots:
        address = snapshot.output.address
        assert address >> 18 == snapshot.request.tag, f"vector {snapshot.ordinal}: tag"
        assert (address >> 5) & 0x1FFF == snapshot.request.set_index, (
            f"vector {snapshot.ordinal}: set"
        )
        assert (address >> 3) & 0x3 == snapshot.request.bank, f"vector {snapshot.ordinal}: bank"
        assert address & 0x7 == 0, f"vector {snapshot.ordinal}: low three bits"


@pytest.mark.scenario("S-TXSNP-DONOTGOTOSD")
def test_do_not_go_to_sd(txsnp_env):
    """Check independent do_not_go_to_sd propagation at C-TXSNP-DONOTGOTOSD.

    Cross all four (do_not_go_to_sd, ret_to_src) pairs with the four
    (snoop_ready, task_valid) pairs and chi_opcode values 0x01 and 0x12.
    Freeze do_not_go_to_sd from its own planned input in each background.
    Compare both control outputs in the same stable snapshot. The single-hot
    control pairs distinguish swapped or tied outputs, and the background
    changes expose unintended gating. Finish with 32 matched ordinals.
    """
    pairs = ((0, 0), (1, 0), (0, 1), (1, 1))
    _run_plan(txsnp_env, "C-TXSNP-DONOTGOTOSD", _control_vectors(pairs), 32)


@pytest.mark.scenario("S-TXSNP-RETTOSRC")
def test_return_to_source(txsnp_env):
    """Check independent ret_to_src propagation at C-TXSNP-RETTOSRC.

    Cross all four (ret_to_src, do_not_go_to_sd) pairs with the four
    (snoop_ready, task_valid) pairs and chi_opcode values 0x01 and 0x12.
    Freeze ret_to_src from its own planned input in each background, and
    compare the other control bit in the same stable snapshot. Hold the
    other control bit fixed when comparing a ret_to_src toggle so a
    shared or gated output is distinguishable. Finish with 32 matched ordinals.
    """
    pairs = ((0, 0), (0, 1), (1, 0), (1, 1))
    _run_plan(txsnp_env, "C-TXSNP-RETTOSRC", _control_vectors(pairs), 32)


@pytest.mark.scenario("S-TXSNP-MASK")
def test_target_mask(txsnp_env):
    """Check both target_mask values at C-TXSNP-MASK.

    For each (snoop_ready, task_valid) pair, submit target_mask=0 and then
    target_mask=1 while holding the payload and control bits fixed. Freeze
    the expected output pair (0, 1) for every background. Compare each
    stable snapshot, including the zero-mask sample, to distinguish a
    constant, inverted, or handshake-gated mask. Finish with eight matched
    ordinals across the four pairs.
    """
    vectors = (
        _vector(
            dict(snoop_ready=ready, task_valid=valid, target_mask=mask),
            dict(task_ready=ready, snoop_valid=valid, target_mask=mask),
        )
        for (ready, valid), mask in product(_QUADRANTS, (0, 1))
    )
    _run_plan(txsnp_env, "C-TXSNP-MASK", vectors, 8)


@pytest.mark.scenario("S-TXSNP-ADDR")
def test_native_address_and_sideband_rails(txsnp_env):
    """Compare low and high leaf values without granting either side permission."""
    low = _vector(
        dict(snoop_ready=0, task_valid=0, txn_id=0, fwd_nid=0, fwd_txn_id=0,
             chi_opcode=0, tag=0, set_index=0, bank=0, target_mask=0,
             ret_to_src=0, do_not_go_to_sd=0),
        dict(task_ready=0, snoop_valid=0, txn_id=0, fwd_nid=0, fwd_txn_id=0,
             opcode=0, address=0, target_mask=0, ret_to_src=0, do_not_go_to_sd=0),
    )
    high = _vector(
        dict(snoop_ready=1, task_valid=0, txn_id=0xFFF, fwd_nid=0x7FF, fwd_txn_id=0xFFF,
             chi_opcode=0x7F, tag=0x7FF_FFFF, set_index=0x1FFF, bank=3, target_mask=1,
             ret_to_src=1, do_not_go_to_sd=1),
        dict(task_ready=1, snoop_valid=0, txn_id=0xFFF, fwd_nid=0x7FF, fwd_txn_id=0xFFF,
             opcode=0x1F, address=0x1FFF_FFFF_FFF8, target_mask=1, ret_to_src=1, do_not_go_to_sd=1),
    )
    parked = _vector(
        dict(snoop_ready=0, task_valid=1, txn_id=0, fwd_nid=0, fwd_txn_id=0,
             chi_opcode=0, tag=0, set_index=0, bank=0, target_mask=0,
             ret_to_src=0, do_not_go_to_sd=0),
        dict(task_ready=0, snoop_valid=1, txn_id=0, fwd_nid=0, fwd_txn_id=0,
             opcode=0, address=0, target_mask=0, ret_to_src=0, do_not_go_to_sd=0),
    )
    _run_plan(txsnp_env, "C-TXSNP-ADDR", (low, high, low, parked, low), expected_count=5)


@pytest.mark.random
@pytest.mark.scenario("S-TXSNP-TXNID", "S-TXSNP-FWDNID", "S-TXSNP-FWDTXNID")
def test_random_joint_identity(txsnp_env, request):
    """Compare three jointly varying identities against frozen leaf-port values."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    # A unique low portion for every role and phase makes swaps and stale
    # values distinguishable even when the two transaction MSBs agree.
    low_values = iter(Random(seed).sample(range(0x100, 0x700), 36))
    identities = []
    for current_msb, forward_msb in product((0, 1), repeat=2):
        for _ in range(3):
            identities.append(dict(
                txn_id=(current_msb << 11) | next(low_values),
                fwd_nid=next(low_values),
                fwd_txn_id=(forward_msb << 11) | next(low_values),
            ))

    vectors = (_vector(identity, identity) for identity in identities)
    # All three identity checkpoints use the same group and compare all three
    # outputs. Sample that group once per full-field comparison.
    _run_plan(txsnp_env, "C-TXSNP-TXNID", vectors, expected_count=12)
    print(f"TXSNP joint identity pytest seed={seed}, frozen identities={identities!r}")
