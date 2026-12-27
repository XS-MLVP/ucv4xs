"""Verify the two admitted same-clock MSI crossings at the L2Top boundary."""

import pytest

from suites.cache.l2.testbenches.l2top.env import replay_public_inputs


START = 1048
LENGTH = 120
REQUESTS = ((29, 40, 0x055), (52, 63, 0x1AA))


def check_msi_handoff(samples):
    assert tuple(samples) == tuple(range(LENGTH + 1)), "MSI sampling window incomplete"
    last_payload = None
    previous_valid = False
    for edge, (valid, payload, ack) in samples.items():
        assert valid == previous_valid, ("MSI one-edge valid", edge, valid, previous_valid)
        if last_payload is not None:
            assert payload == last_payload, ("MSI captured payload/hold", edge, payload, last_payload)
        expected_ack = any(start + 7 <= edge < end + 7 for start, end, _ in REQUESTS)
        assert ack == expected_ack, ("MSI ack pass-through", edge, ack, expected_ack)
        previous_valid = False
        for start, end, message in REQUESTS:
            if start <= edge < end:
                previous_valid = True
                last_payload = message


def test_msi_same_clock_handoff(l2top_reset_asserted_before_first_eval):
    dut = l2top_reset_asserted_before_first_eval
    port = dut.GetXPort()
    initial = {pin: 0 for pin in port.GetKeys() if pin != "clock" and port.Get(pin).IsInIO()}
    initial.update(reset=1, io_dft_reset_lgc_rst_n=1)
    changes = {0: initial, 6: {"reset": 0}}
    # Event and ack intervals are the AXIRegIMSIC/IMSICGateWay witnesses in
    # operator_inputs/msi-axi-gateway-20261222/review.md.  They are not derived
    # from the L2Top output being checked.
    for start, end, message in REQUESTS:
        changes[START + start] = {"io_msiInfo_fromTile_valid": 1, "io_msiInfo_fromTile_bits": message}
        changes[START + end] = {"io_msiInfo_fromTile_valid": 0}
        changes[START + start + 7] = {"io_msiAck_fromCore": 1}
        changes[START + end + 7] = {"io_msiAck_fromCore": 0}
    samples = {}

    def observe(edge, read):
        if edge >= START:
            samples[edge - START] = tuple(read(key) for key in (
                "io_msiInfo_toCore_valid", "io_msiInfo_toCore_bits", "io_msiAck_toTile",
            ))

    replay_public_inputs(dut, changes, START + LENGTH + 1, observe)
    check_msi_handoff(samples)
    for edge, field, message in (
        (30, 0, "MSI one-edge valid"),
        (44, 1, "MSI captured payload/hold"),
        (36, 2, "MSI ack pass-through"),
    ):
        malformed = dict(samples)
        value = list(malformed[edge])
        value[field] ^= 1
        malformed[edge] = tuple(value)
        with pytest.raises(AssertionError, match=message):
            check_msi_handoff(malformed)
