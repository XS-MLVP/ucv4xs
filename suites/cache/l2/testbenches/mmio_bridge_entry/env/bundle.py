"""Bind the captured MMIOBridgeEntry export to the installed Toffee Bundle."""

from types import MappingProxyType

from toffee import Bundle


# Current public-9b0eeb0a5 / DefaultConfig cut. Directions are DUT-relative.
PORTS = MappingProxyType({
    "clock": (1, "input"),
    "reset": (1, "input"),
    "io_req_ready": (1, "output"),
    "io_req_valid": (1, "input"),
    "io_req_bits_opcode": (4, "input"),
    "io_req_bits_size": (2, "input"),
    "io_req_bits_source": (5, "input"),
    "io_req_bits_address": (48, "input"),
    "io_req_bits_user_memBackType_MM": (1, "input"),
    "io_req_bits_user_memPageType_NC": (1, "input"),
    "io_req_bits_mask": (8, "input"),
    "io_req_bits_data": (64, "input"),
    "io_req_bits_corrupt": (1, "input"),
    "io_resp_ready": (1, "input"),
    "io_resp_valid": (1, "output"),
    "io_resp_bits_opcode": (4, "output"),
    "io_resp_bits_size": (2, "output"),
    "io_resp_bits_source": (5, "output"),
    "io_resp_bits_denied": (1, "output"),
    "io_resp_bits_data": (64, "output"),
    "io_resp_bits_corrupt": (1, "output"),
    "io_chi_tx_req_ready": (1, "input"),
    "io_chi_tx_req_valid": (1, "output"),
    "io_chi_tx_req_bits_txnID": (12, "output"),
    "io_chi_tx_req_bits_opcode": (7, "output"),
    "io_chi_tx_req_bits_size": (3, "output"),
    "io_chi_tx_req_bits_addr": (48, "output"),
    "io_chi_tx_req_bits_allowRetry": (1, "output"),
    "io_chi_tx_req_bits_order": (2, "output"),
    "io_chi_tx_req_bits_pCrdType": (4, "output"),
    "io_chi_tx_req_bits_memAttr_device": (1, "output"),
    "io_chi_tx_req_bits_memAttr_ewa": (1, "output"),
    "io_chi_tx_dat_ready": (1, "input"),
    "io_chi_tx_dat_valid": (1, "output"),
    "io_chi_tx_dat_bits_tgtID": (11, "output"),
    "io_chi_tx_dat_bits_txnID": (12, "output"),
    "io_chi_tx_dat_bits_respErr": (2, "output"),
    "io_chi_tx_dat_bits_ccID": (2, "output"),
    "io_chi_tx_dat_bits_dataID": (2, "output"),
    "io_chi_tx_dat_bits_traceTag": (1, "output"),
    "io_chi_tx_dat_bits_be": (32, "output"),
    "io_chi_tx_dat_bits_data": (256, "output"),
    "io_chi_tx_dat_bits_dataCheck": (32, "output"),
    "io_chi_tx_dat_bits_poison": (4, "output"),
    "io_chi_rx_rsp_valid": (1, "input"),
    "io_chi_rx_rsp_bits_srcID": (11, "input"),
    "io_chi_rx_rsp_bits_opcode": (5, "input"),
    "io_chi_rx_rsp_bits_respErr": (2, "input"),
    "io_chi_rx_rsp_bits_dbID": (12, "input"),
    "io_chi_rx_rsp_bits_pCrdType": (4, "input"),
    "io_chi_rx_rsp_bits_traceTag": (1, "input"),
    "io_chi_rx_dat_ready": (1, "output"),
    "io_chi_rx_dat_valid": (1, "input"),
    "io_chi_rx_dat_bits_respErr": (2, "input"),
    "io_chi_rx_dat_bits_data": (256, "input"),
    "io_chi_rx_dat_bits_dataCheck": (32, "input"),
    "io_chi_rx_dat_bits_poison": (4, "input"),
    "io_id": (1, "input"),
    "io_pCrd_query_valid": (1, "output"),
    "io_pCrd_query_bits_pCrdType": (4, "output"),
    "io_pCrd_query_bits_srcID": (11, "output"),
    "io_pCrd_grant": (1, "input"),
    "io_waitOnReadReceipt": (1, "output"),
    "io_isRead": (1, "output"),
})

# Execution owns clock. One InputDriver owns every other input, including reset.
DRIVE_OWNERS = MappingProxyType({
    "clock": "execution",
    **{
        name: "input_driver"
        for name, (_, direction) in PORTS.items()
        if direction == "input" and name != "clock"
    },
})
DRIVEN_PORTS = tuple(
    name for name, (_, direction) in PORTS.items()
    if direction == "input" and name != "clock"
)
OUTPUT_PORTS = tuple(
    name for name, (_, direction) in PORTS.items() if direction == "output"
)

if tuple(DRIVE_OWNERS) != ("clock", *DRIVEN_PORTS):
    raise RuntimeError("input ownership does not partition the exported inputs")


def bind_bundle(dut):
    """Reject a missing, changed, aliased or unknown pin before creating drivers."""
    xport = getattr(dut, "xport", None)
    if xport is None:
        raise ValueError("MMIOBridgeEntry export has no native xport")

    actual_names = tuple(xport.GetKeys())
    if len(actual_names) != len(set(actual_names)):
        raise ValueError("MMIOBridgeEntry export contains duplicate port names")
    actual = set(actual_names)
    missing = sorted(PORTS.keys() - actual)
    unexpected = sorted(actual - PORTS.keys())
    if missing or unexpected:
        raise ValueError(
            f"MMIOBridgeEntry port inventory: {missing=} {unexpected=}"
        )

    handles = {}
    for name, (width, direction) in PORTS.items():
        pin = getattr(dut, name, None)
        if pin is None:
            raise ValueError(f"missing MMIOBridgeEntry field {name}")

        # Native XData stores scalar pins with W() == 0.
        actual_width = max(1, pin.W())
        if actual_width != width:
            raise ValueError(f"{name} width: expected {width}, got {actual_width}")

        expected_direction = pin.In if direction == "input" else pin.Out
        if pin.mIOType != expected_direction:
            raise ValueError(f"{name} direction: expected DUT {direction}")

        handle = pin.CSelf()
        if handle in handles:
            raise ValueError(
                f"duplicate MMIOBridgeEntry pin: {handles[handle]} and {name}"
            )
        handles[handle] = name

        registered = xport.Get(name)
        if registered is None or registered.CSelf() != handle:
            raise ValueError(
                f"{name} is not bound to its registered native port"
            )

    return Bundle.bind(
        dut,
        {name: name for name in PORTS},
        path="mmio_bridge_entry",
    )
