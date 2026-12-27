"""Ordered MMIO traffic through the real L2Top bridge and buffer."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_ordered_mmio, check_ordered_mmio_overlap
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.mmio_bridge import OrderedMmioMonitor, OrderedMmioOverlapDriver, OrderedMmioOverlapMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES


@pytest.mark.parametrize(("mode", "vector_sha", "fst_sha"), [
    ("read", "7a96e997c5e4e579d173f66b610bdada3e3b140bce22b1895dcd417b083c15c9",
     "08f1de206e7620c0e48bef35205539130937fdde7cafdf9ed99d641b5ba15092"),
    ("late", "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
     "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b"),
    ("hold", "0a14285647dd161b9ae8cb09474407ab6ba37da52221ecccfa87ffbee363eaa3",
     "987ba802ce32b5f753808bba52103e527105626578d41e9a0cc2b721758a0a6f"),
    ("store", "88648573ff85e54371a0c9d9855ec92cd333de90ac080f65a2c2a52cd1e9664c",
     "b4f686becfd7cc327d6885990f6db095a13ece10589832158fe0df6cfb00edfe"),
], ids=("read", "late", "hold", "store"))
def test_ordered_mmio(l2top_reset_asserted_before_first_eval, record_property, mode, vector_sha, fst_sha):
    changes = bound_outer_projection(
        "mmio-bridge-ordered-20261222", mode, vector_sha, fst_sha, 1222, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = OrderedMmioMonitor(dut)
    replay_public_inputs(dut, changes, 1222, monitor.sample)
    monitor.finish()
    assert monitor.credits == FULL_LINK_BALANCES, ("MMIO six-link settlement", monitor.credits)
    check_ordered_mmio(monitor, mode)

    edge, channel, word = next(event for event in monitor.chi if event[1] in ("rx_dat", "tx_dat"))
    corrupted = [(e, ch, raw ^ (1 << 130) if (e, ch) == (edge, channel) else raw)
                 for e, ch, raw in monitor.chi]
    with pytest.raises(AssertionError, match="ordered MMIO CHI flits"):
        check_ordered_mmio(monitor, mode, chi=corrupted)
    occupancy = dict(monitor.occupancy)
    edge = 1081 if mode == "late" else 1070
    _, receipt, waiting, selected = occupancy[edge]
    occupancy[edge] = (1, receipt, waiting, selected)
    with pytest.raises(AssertionError, match="ordered MMIO entry lease"):
        check_ordered_mmio(monitor, mode, occupancy=occupancy)
    print(f"Ordered MMIO {mode}: two complete byte-qualified accesses through bridge entry 0")


def test_ordered_mmio_receipt_overlap(l2top_reset_asserted_before_first_eval, record_property):
    changes = bound_outer_projection(
        "mmio-bridge-ordered-20261222", "late",
        "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
        "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b",
        1222, record_property,
    )
    startup = {edge: pins for edge, pins in changes.items() if edge < 1062}
    dut = l2top_reset_asserted_before_first_eval
    monitor = OrderedMmioOverlapMonitor(dut)
    driver = OrderedMmioOverlapDriver(monitor, (0x80200000, 0x80200028))
    replay_public_inputs(dut, startup, 1222, monitor.sample, drive=driver.prepare)
    monitor.finish()
    assert monitor.credits == FULL_LINK_BALANCES, ("MMIO six-link settlement", monitor.credits)
    milestones = check_ordered_mmio_overlap(monitor)
    for event, edges in milestones.items():
        record_property(event, ",".join(map(str, edges)))

    receipt_edge = milestones["wire_receipt"][0]
    second_req = milestones["wire_req"][1]
    early = [(receipt_edge, channel, word) if edge == second_req else (edge, channel, word)
             for edge, channel, word in monitor.chi]
    with pytest.raises(AssertionError, match="MMIO overlap request before old receipt"):
        check_ordered_mmio_overlap(monitor, chi=early)
    wrong_id = [(edge, channel, word ^ (1 << 26) if edge == second_req else word)
                for edge, channel, word in monitor.chi]
    with pytest.raises(AssertionError, match="MMIO overlap wire REQ identity"):
        check_ordered_mmio_overlap(monitor, chi=wrong_id)
    print(f"Ordered MMIO receipt overlap: {milestones}, credits {dict(monitor.credits)}")
