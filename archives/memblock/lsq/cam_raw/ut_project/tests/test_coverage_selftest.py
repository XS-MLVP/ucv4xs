"""Coverage-model self-check (definition/sampling smoke, not DUT functional credit).

This test uses `capture=False` so auxiliary smoke samples never enter the formal
functional-coverage JSON.  It verifies that every CoverGroupDef constructs, every
bin and cross is reachable through the documented sampling API, and the
classifiers/tracker follow the design-spec categories.
"""

import pytest

from coverage import (
    KEY_MASK,
    CoverageModel,
    PortWrite,
    ReuseTracker,
)


@pytest.mark.selftest
def test_coverage_model_definitions_and_sampling_smoke():
    model = CoverageModel(capture=False, prefix="covselftest")

    # CAM-WRITE: all 56 slots via all 3 ports + every address-relation bin.
    edge = 0
    for slot in range(56):
        for port in range(3):
            edge += 1
            model.sample_write(
                [PortWrite(port, slot, data=(slot * 3 + port) & KEY_MASK)],
                edge=edge,
            )
    multi_cases = (
        ((0, 0), (1, 1)),    # p0+p1: same bank contiguous
        ((0, 3), (2, 5)),    # p0+p2: same bank noncontiguous
        ((1, 6), (2, 7)),    # p1+p2: bank boundary (bank0/bank1)
        ((0, 0), (1, 20)),   # p0+p1: cross bank nonadjacent
        ((1, 0), (2, 55)),   # p1+p2: first/last
    )
    for ports_and_slots in multi_cases:
        edge += 1
        model.sample_write(
            [PortWrite(port, slot, data=(slot + 7) & KEY_MASK)
             for port, slot in ports_and_slots],
            edge=edge,
        )
    edge += 1
    model.sample_write(
        [PortWrite(0, 10, 1), PortWrite(1, 11, 2), PortWrite(2, 13, 3)],
        edge=edge,
    )
    assert model.write.coverage == pytest.approx(100.0)

    # CAM-TIMING: three phases x two ports x two widths + legal key visibility.
    for phase in ("before_accept_n", "after_accept_n_before_n1", "after_n1"):
        visible = "old_key" if phase != "after_n1" else "new_key"
        for query_port in (0, 1):
            for width in ("single_port", "multi_port"):
                model.sample_timing(
                    phase=phase,
                    query_port=query_port,
                    write_width=width,
                    visible_key=visible,
                )
    assert model.timing.coverage == pytest.approx(100.0)

    # CAM-HOLD: idle, drained, poisoned classes x activity.
    model.sample_hold(window="idle_no_writes")
    model.sample_hold(window="drained_after_writes")
    for addr in (5, 6, 56):
        for mixed in (False, True):
            model.sample_hold(
                window="poisoned_disabled_port",
                poison_active=True,
                poison_addr=addr,
                mixed_with_legal_write=mixed,
            )
    assert model.hold.coverage == pytest.approx(100.0)

    # CAM-MATCH: four result classes on both ports, key boundaries, bit walk.
    masks = (0, 1 << 5, (1 << 1) | (1 << 3), (1 << 0) | (1 << 10))
    keys = (0, KEY_MASK, 0x123456)
    index = 0
    for mask in masks:
        for query_port in (0, 1):
            model.sample_match(
                query_port=query_port,
                observed_mask=mask,
                query_key=keys[index % len(keys)],
            )
            index += 1
    for bit in range(24):
        for polarity in ("positive_exact_match", "negative_single_bit_flip"):
            mask = (1 << 0) if polarity == "positive_exact_match" else 0
            model.sample_match(
                query_port=bit % 2,
                observed_mask=mask,
                query_key=0 if polarity == "positive_exact_match" else (1 << bit),
                bit_walk_active=True,
                bit_walk_bit=bit,
                bit_walk_polarity=polarity,
            )
    assert model.match.coverage == pytest.approx(100.0)

    # CAM-PORTS: hit patterns x modes x key relation and hit-set relations.
    port_masks = (
        (0, 0),
        (1 << 0, 0),
        (0, 1 << 10),
        (1 << 0, 1 << 0),
        (1 << 0, 1 << 10),
        ((1 << 0) | (1 << 2), (1 << 0) | (1 << 10)),
    )
    for mask_0, mask_1 in port_masks:
        for check_line_0 in (0, 1):
            for check_line_1 in (0, 1):
                for same_key in (True, False):
                    model.sample_ports(
                        observed_mask_0=mask_0,
                        observed_mask_1=mask_1,
                        query_key_0=0x123456,
                        query_key_1=0x123456 if same_key else 0x654321,
                        check_line_0=check_line_0,
                        check_line_1=check_line_1,
                    )
    assert model.ports.coverage == pytest.approx(100.0)

    # CAM-SCOPE: two modes x three key relations x two ports, low bits 0..3.
    index = 0
    for check_line in (0, 1):
        for relation in ("same_key", "same_line_diff_word", "different_line"):
            for query_port in (0, 1):
                stashed_low = index % 4
                stored_key = (0x2A5A5A & ~0x3) | stashed_low
                query_key = stored_key
                if relation == "same_line_diff_word":
                    query_key = stored_key ^ (1 << (index % 2))
                elif relation == "different_line":
                    query_key = stored_key ^ (1 << 5)
                expected_hit = (relation == "same_key") or (
                    check_line == 1 and relation == "same_line_diff_word")
                target_slot = index % 56
                model.sample_scope(
                    check_line=check_line,
                    query_port=query_port,
                    query_key=query_key,
                    stored_key=stored_key,
                    target_slot=target_slot,
                    observed_mask=(1 << target_slot) if expected_hit else 0,
                )
                index += 1
    assert model.scope.coverage == pytest.approx(100.0)

    # CAM-REUSE: rewrite relation x interleave and old/new key evidence.
    for relation in ("adjacent_same_port", "adjacent_cross_port",
                     "delayed_same_port", "delayed_cross_port"):
        for interleave in ("no_interleave", "cross_bank_interleave"):
            model.sample_reuse_rewrite(relation=relation, interleave=interleave)
    for checked_key in ("old_key_after_rewrite", "new_key_after_rewrite"):
        for phase in ("during_sequence_visible", "after_drain"):
            model.sample_reuse_query(
                checked_key=checked_key,
                phase=phase,
                observed_hit=(checked_key == "new_key_after_rewrite"),
            )
    assert model.reuse.coverage == pytest.approx(100.0)

    # Every group reports goal met with no illegal hits and full sample counts.
    for group in model.groups:
        report = group.report()
        assert report["goal_met"] is True, group.instance
        assert report["has_illegal"] is False, group.instance
        assert report["samples"] > 0, group.instance


@pytest.mark.selftest
def test_reuse_tracker_classifies_rewrite_history():
    tracker = ReuseTracker()
    assert tracker.accept(1, [PortWrite(0, 3)]) == []
    assert tracker.accept(2, [PortWrite(1, 3)]) == [
        (3, "adjacent_cross_port", "no_interleave")]
    assert tracker.accept(3, [PortWrite(0, 20)]) == []
    assert tracker.accept(4, [PortWrite(1, 3)]) == [
        (3, "delayed_same_port", "cross_bank_interleave")]
