"""Directed two-state leaf tests through the registered logical transaction API.

The frozen drive plan supplies the expected values. The field correspondence
in P-SELECT through P-RETURN is an inferred structural expectation for the
leaf, independent of sampled values. The control combinations are width-legal
port probes. Producer permissions and transaction semantics remain open.
"""

from dataclasses import replace
from itertools import product

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistLevels
from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import FIELD_WIDTHS


def _word_pattern(base):
    return sum((base ^ (index * 0x01020408)) << (32 * index) for index in range(8))


# Two asymmetric sets from the verification spec. Equal-width paths differ.
_MIXED = MbistLevels(
    array=0x25, all=0, req=1, writeen=0, be=0x96E21740B509C36A,
    addr=0x0123, indata=_word_pattern(0x96E2174B), readen=1,
    addr_rd=0x1204, ack=0, outdata=_word_pattern(0x531DC8A6),
)
_OTHER = MbistLevels(
    array=0x52, all=1, req=0, writeen=1, be=0x35108D2F4AC7E9B6,
    addr=0x14C1, indata=_word_pattern(0x45A1C268), readen=0,
    addr_rd=0x06E2, ack=1, outdata=_word_pattern(0x8B640FE3),
)
_ZERO = MbistLevels(**{field: 0 for field in FIELD_WIDTHS})
_ONES = MbistLevels(**{field: (1 << width) - 1 for field, width in FIELD_WIDTHS.items()})
_WRITE_HIGH = replace(_MIXED, req=0, writeen=0, be=1 << 63, addr=1 << 12, indata=1 << 255)


def _walk(levels, field, values):
    return tuple(replace(levels, **{field: value}) for value in values)


def _sweep(field):
    width = FIELD_WIDTHS[field]
    return _walk(_MIXED, field, (
        0, (1 << width) - 1, *(1 << bit for bit in range(width)),
        getattr(_MIXED, field), getattr(_OTHER, field),
    ))


def _cross(field, values, **control_axes):
    """Hold each control cell while changing only the target field."""
    return tuple(
        vector
        for cell in product(*control_axes.values())
        for vector in _walk(
            replace(_MIXED, **dict(zip(control_axes, cell, strict=True))), field, values
        )
    )


def _selection_changes():
    # The first transition flips both controls and changes the array.
    return (
        _MIXED,
        _OTHER,
        replace(_MIXED, req=0, all=0, array=0x40),
        replace(_OTHER, req=1, all=1, array=0x25),
    )


def _enable_changes():
    # Walk the four read/write cells at each req level. Payloads are held.
    cells = ((0, 0), (0, 1), (1, 1), (1, 0), (0, 0))
    return tuple(
        replace(_MIXED, req=req, readen=readen, writeen=writeen)
        for req in (0, 1)
        for readen, writeen in cells
    )


def _write_cross(field):
    return _cross(
        field, (getattr(_MIXED, field), 1 << (FIELD_WIDTHS[field] - 1), getattr(_OTHER, field)),
        req=(0, 1), writeen=(0, 1),
    )


def _execute_case(mbist_intf_l2_env, field, directed):
    # A/B differ in the target only. Even the repeated B needs its own ledger entry.
    alternate = replace(_MIXED, **{field: getattr(_OTHER, field)})
    same_target = _MIXED.as_fields()
    plan = (*directed, _MIXED, alternate, alternate, _MIXED, _ZERO, _MIXED, _ONES, _MIXED)

    # The agent confirms all input readbacks and all 11 full-width comparisons
    # at each window, then reconciles its comparison ledger before returning.
    snapshots = mbist_intf_l2_env.execute(plan)
    assert tuple(snapshot.window_id for snapshot in snapshots) == tuple(range(1, len(plan) + 1))

    after_zero, after_ones = snapshots[-3], snapshots[-1]
    assert after_zero.outputs == same_target
    assert after_ones.outputs == same_target
    assert after_zero.outputs == after_ones.outputs


@pytest.mark.scenario("SC-SELECT-ARRAY")
def test_select_array_bit_patterns_and_control_cross(mbist_intf_l2_env):
    """REQ-FWD-ARRAY / C-FWD-ARRAY, P-SELECT and RTL line 27.

    Drive array 0, 0x7f, each one-hot bit 0 through 6, and 0x25 and 0x52.
    Change array in all four req x all cells, then vary selection and
    controls together across cells. At req=0 and all=1, array=0x40 must
    reach the array output as 0x40. The two control outputs track their
    own frozen inputs.
    """
    cells = _cross("array", (0x25, 0x40, 0x52), req=(0, 1), all=(0, 1))
    _execute_case(mbist_intf_l2_env, "array", (*_sweep("array"), *cells, *_selection_changes()))



@pytest.mark.scenario("SC-SELECT-ALL")
def test_select_all_transitions_with_array_and_request(mbist_intf_l2_env):
    """REQ-FWD-ALL / C-FWD-ALL, P-SELECT and RTL line 28.

    Hold a nonzero mixed array value and toggle all in both directions at
    each req level. Then vary array and controls together across the four
    cells. The all output follows its input; a held array remains intact
    and req follows its own input, including the opposite-level cells.
    """
    cells = _cross("all", (0, 1, 0), req=(0, 1))
    _execute_case(mbist_intf_l2_env, "all", (*cells, *_selection_changes()))



@pytest.mark.scenario("SC-SELECT-REQ")
def test_select_request_transitions_with_independent_return(mbist_intf_l2_env):
    """REQ-FWD-REQ / C-FWD-REQ, P-SELECT and RTL line 29.

    Toggle req both ways with all, nonzero forward payloads, ack and
    outdata held. Use both opposite-level req/all and req/ack pairings,
    and vary selection and controls together across cells. The req
    output tracks the frozen req; all other outputs track their own
    inputs, including held forward payloads and both reverse fields.
    """
    cells = _cross("req", (0, 1, 0), all=(0, 1), ack=(0, 1))
    _execute_case(mbist_intf_l2_env, "req", (*cells, *_selection_changes()))



@pytest.mark.scenario("SC-WRITE-ENABLE")
def test_write_enable_transitions_in_read_write_control_cross(mbist_intf_l2_env):
    """REQ-FWD-WRITEEN / C-FWD-WRITEEN, P-WRITE and RTL line 30.

    Toggle writeen both ways under each req level with nonzero mask,
    address and data. At each req level, walk all readen x writeen
    cells and vary the payloads. The writeen output follows its input;
    each read or write field follows its own input with either enable
    held or changing.
    """
    flips = _cross("writeen", (0, 1, 0), req=(0, 1))
    _execute_case(mbist_intf_l2_env, "writeen", (*flips, *_enable_changes(), _MIXED, _OTHER))



@pytest.mark.scenario("SC-WRITE-MASK")
def test_write_mask_all_bits_across_request_and_enable(mbist_intf_l2_env):
    """REQ-FWD-BE / C-FWD-BE, P-WRITE and RTL line 31.

    Sweep 0, all ones, one-hot bits 0 through 63 and both mixed masks.
    Vary be alone in all four req x writeen cells, then vary be with
    addr and indata. The full mask follows be even at req=writeen=0
    with bit 63 set. Changing be leaves a held indata unchanged.
    """
    _execute_case(mbist_intf_l2_env, "be", (*_sweep("be"), *_write_cross("be"), _MIXED, _OTHER, _WRITE_HIGH))



@pytest.mark.scenario("SC-WRITE-ADDR")
def test_write_address_all_bits_with_distinct_read_address(mbist_intf_l2_env):
    """REQ-FWD-ADDR / C-FWD-ADDR, P-WRITE and RTL line 32.

    Sweep 0, 0x1fff, one-hot bits 0 through 12 and both mixed write
    addresses with a distinct mixed read address. Vary addr alone in
    all four req x writeen cells, then change both unequal addresses
    and the write payload together. The full write and read addresses
    track their respective frozen inputs, including both top bits.
    """
    _execute_case(
        mbist_intf_l2_env, "addr", (*_sweep("addr"), *_write_cross("addr"), _MIXED, _OTHER, _WRITE_HIGH)
    )



@pytest.mark.scenario("SC-WRITE-DATA")
def test_write_data_all_bits_with_independent_mask_and_return(mbist_intf_l2_env):
    """REQ-FWD-INDATA / C-FWD-INDATA, P-WRITE and RTL line 33.

    Sweep 0, all ones, one-hot bits 0 through 255 and both mixed 256-bit
    words. Keep a distinct mixed outdata in the sweep. Vary indata alone
    in all four req x writeen cells, then vary it with be, addr and the
    distinct return data. The full write output follows indata even
    with req or writeen low and with a partial or zero mask.
    """
    zero_mask = replace(_WRITE_HIGH, be=0)
    _execute_case(
        mbist_intf_l2_env, "indata",
        (*_sweep("indata"), *_write_cross("indata"), _MIXED, _OTHER, _WRITE_HIGH, zero_mask),
    )



@pytest.mark.scenario("SC-READ-ENABLE")
def test_read_enable_transitions_in_read_write_control_cross(mbist_intf_l2_env):
    """REQ-FWD-READEN / C-FWD-READEN, P-READ and RTL line 34.

    Toggle readen both ways with a nonzero read address held. At each req
    level walk all four readen x writeen cells, then change control and
    payloads together. With both enables high the two enable outputs
    are high, and both addresses and payloads match their own inputs.
    """
    flips = _cross("readen", (0, 1, 0), req=(0, 1))
    _execute_case(mbist_intf_l2_env, "readen", (*flips, *_enable_changes(), _MIXED, _OTHER))



@pytest.mark.scenario("SC-READ-ADDR")
def test_read_address_all_bits_with_distinct_write_address(mbist_intf_l2_env):
    """REQ-FWD-ADDR-RD / C-FWD-ADDR-RD, P-READ and RTL line 35.

    Sweep 0, 0x1fff, one-hot bits 0 through 12 and both mixed read
    addresses with a distinct mixed write address. At each req level,
    vary addr_rd alone in each readen x writeen cell, then change both
    unequal addresses together. The full read address follows its
    input even when readen is low or both enables are high.
    """
    cells = _cross(
        "addr_rd", (0x1204, 0x1000, 0x06E2), req=(0, 1), readen=(0, 1), writeen=(0, 1)
    )
    simultaneous = replace(_MIXED, req=1, readen=1, writeen=1)
    _execute_case(mbist_intf_l2_env, "addr_rd", (*_sweep("addr_rd"), *cells, simultaneous, _OTHER))



@pytest.mark.scenario("SC-RETURN-ACK")
def test_return_ack_transitions_with_request_and_enables_held_or_changed(mbist_intf_l2_env):
    """REQ-RET-ACK / C-RET-ACK, P-RETURN and RTL line 36.

    Toggle pipeline ack both ways with nonzero outdata held at each req
    level, including both req/ack opposite-level pairs. Then hold ack
    while changing req and read/write enables. The ack output tracks
    pipeline ack in every window, including repeats, and the return
    data and forward outputs follow their respective inputs.
    """
    flips = _cross("ack", (0, 1, 0), req=(0, 1))
    held = tuple(
        replace(_MIXED, req=req, readen=req, writeen=req, ack=ack)
        for ack in (0, 1)
        for req in (0, 1, 0)
    )
    _execute_case(mbist_intf_l2_env, "ack", (*flips, *held))



@pytest.mark.scenario("SC-RETURN-DATA")
def test_return_data_all_bits_across_request_and_ack(mbist_intf_l2_env):
    """REQ-RET-OUTDATA / C-RET-OUTDATA, P-RETURN and RTL line 37.

    Sweep 0, all ones, one-hot bits 0 through 255 and both mixed return
    words with a distinct mixed write word. Vary outdata alone in all
    four req x ack cells, including nonzero data with both controls
    low. When read/write enables change, exercise held return data and
    simultaneous distinct write/return changes. Both full-width data
    outputs and ack track their respective frozen inputs.
    """
    cells = _cross(
        "outdata", (_MIXED.outdata, 1 << 255, _OTHER.outdata), req=(0, 1), ack=(0, 1)
    )
    held = replace(_MIXED, readen=0, writeen=1)
    _execute_case(mbist_intf_l2_env, "outdata", (*_sweep("outdata"), *cells, _MIXED, held, _OTHER, _MIXED))
