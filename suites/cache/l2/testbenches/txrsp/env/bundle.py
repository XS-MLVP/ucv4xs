"""The 51 public TXRSP pins from the accepted RTL, CSV and Picker export."""

from types import MappingProxyType

from toffee import Bundle, Field


PORTS = MappingProxyType({
    "clock": ("input", 1),
    "reset": ("input", 1),
    "io_pipeRsp_valid": ("input", 1),
    "io_pipeRsp_bits_denied": ("input", 1),
    "io_pipeRsp_bits_tgtID": ("input", 11),
    "io_pipeRsp_bits_srcID": ("input", 11),
    "io_pipeRsp_bits_txnID": ("input", 12),
    "io_pipeRsp_bits_dbID": ("input", 12),
    "io_pipeRsp_bits_chiOpcode": ("input", 7),
    "io_pipeRsp_bits_resp": ("input", 3),
    "io_pipeRsp_bits_fwdState": ("input", 3),
    "io_pipeRsp_bits_pCrdType": ("input", 4),
    "io_pipeRsp_bits_traceTag": ("input", 1),
    "io_mshrRsp_ready": ("output", 1),
    "io_mshrRsp_valid": ("input", 1),
    "io_mshrRsp_bits_tgtID": ("input", 11),
    "io_mshrRsp_bits_txnID": ("input", 12),
    "io_mshrRsp_bits_opcode": ("input", 5),
    "io_mshrRsp_bits_traceTag": ("input", 1),
    "io_out_ready": ("input", 1),
    "io_out_valid": ("output", 1),
    "io_out_bits_qos": ("output", 4),
    "io_out_bits_tgtID": ("output", 11),
    "io_out_bits_txnID": ("output", 12),
    "io_out_bits_opcode": ("output", 5),
    "io_out_bits_respErr": ("output", 2),
    "io_out_bits_resp": ("output", 3),
    "io_out_bits_fwdState": ("output", 3),
    "io_out_bits_cBusy": ("output", 3),
    "io_out_bits_dbID": ("output", 12),
    "io_out_bits_pCrdType": ("output", 4),
    "io_out_bits_tagOp": ("output", 2),
    "io_out_bits_traceTag": ("output", 1),
    "io_pipeStatusVec_1_valid": ("input", 1),
    "io_pipeStatusVec_1_bits_channel": ("input", 3),
    "io_pipeStatusVec_1_bits_txChannel": ("input", 3),
    "io_pipeStatusVec_1_bits_mshrTask": ("input", 1),
    "io_pipeStatusVec_2_valid": ("input", 1),
    "io_pipeStatusVec_2_bits_channel": ("input", 3),
    "io_pipeStatusVec_2_bits_txChannel": ("input", 3),
    "io_pipeStatusVec_2_bits_mshrTask": ("input", 1),
    "io_pipeStatusVec_3_valid": ("input", 1),
    "io_pipeStatusVec_3_bits_channel": ("input", 3),
    "io_pipeStatusVec_3_bits_txChannel": ("input", 3),
    "io_pipeStatusVec_3_bits_mshrTask": ("input", 1),
    "io_pipeStatusVec_4_valid": ("input", 1),
    "io_pipeStatusVec_4_bits_channel": ("input", 3),
    "io_pipeStatusVec_4_bits_txChannel": ("input", 3),
    "io_pipeStatusVec_4_bits_mshrTask": ("input", 1),
    "io_toReqArb_blockMSHRReqEntrance": ("output", 1),
    "io_toReqArb_blockSinkBReqEntrance": ("output", 1),
})

# The clock backend has exclusive control of clock. Every other input
# belongs to the TXRSP driver while the transaction environment is active.
DRIVER_INPUTS = tuple(
    name for name, (direction, _) in PORTS.items()
    if direction == "input" and name != "clock"
)


class TxrspBundle:
    """Bind exact public Picker names and verify physical shape before use."""

    def __init__(self, dut):
        for name, (direction, width) in PORTS.items():
            try:
                pin = getattr(dut, name)
            except AttributeError as error:
                raise ValueError(f"missing TXRSP port {name}") from error
            actual_width = pin.mWidth or 1  # Picker exports scalar XData as width 0.
            expected_direction = type(pin).In if direction == "input" else type(pin).Out
            if pin.mIOType != expected_direction or actual_width != width:
                raise ValueError(
                    f"TXRSP port {name} expected {direction}/{width}, "
                    f"got Picker direction {pin.mIOType}/{actual_width}"
                )
        self._bound = Bundle.bind(
            dut, {name: Field(name, width) for name, (_, width) in PORTS.items()}, path="txrsp",
        )

    @property
    def clock(self):
        return self._bound["clock"]

    def driver_signals(self, names=DRIVER_INPUTS):
        names = tuple(names)
        if len(names) != len(set(names)):
            raise ValueError("duplicate TXRSP port in claim")
        for name in names:
            if name not in DRIVER_INPUTS:
                raise ValueError(f"TXRSP driver cannot claim {name}")
        return tuple(self._bound[name] for name in names)

    def drive_inputs(self, values):
        if values.keys() != set(DRIVER_INPUTS):
            raise ValueError("a TXRSP drive must specify every non-clock input")
        for name, value in values.items():
            self._bound[name].ImmSet(value)

    def read(self, name):
        return int(self._bound[name].value)
