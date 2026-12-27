"""One claimed owner and a complete explicit drive image for every input."""

from collections.abc import Mapping

from toffee import Bundle, CombStable, SignalDriver

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import Request, RxData, RxResponse, Stimulus

from .bundle import DRIVEN_PORTS, PORTS


def _bit(name, value):
    if type(value) is not bool:
        raise TypeError(f"{name} requires a bool, got {value!r}")
    return int(value)


def encode(stimulus):
    """Validate typed producer inputs and encode an explicit idle image."""
    if not isinstance(stimulus, Stimulus):
        raise TypeError("stimulus must be a Stimulus")
    for name, payload_type in (
        ("request", Request),
        ("rx_response", RxResponse),
        ("rx_data", RxData),
    ):
        payload = getattr(stimulus, name)
        if payload is not None and not isinstance(payload, payload_type):
            raise TypeError(f"{name} must be a {payload_type.__name__}")

    values = dict.fromkeys(DRIVEN_PORTS, 0)
    values.update(
        reset=_bit("reset", stimulus.reset),
        io_resp_ready=_bit("response_ready", stimulus.response_ready),
        io_chi_tx_req_ready=_bit(
            "tx_request_ready",
            stimulus.tx_request_ready,
        ),
        io_chi_tx_dat_ready=_bit(
            "tx_data_ready",
            stimulus.tx_data_ready,
        ),
        io_id=stimulus.entry_id,
        io_pCrd_grant=_bit("credit_grant", stimulus.credit_grant),
    )
    if (req := stimulus.request) is not None:
        values.update(
            io_req_valid=1,
            io_req_bits_opcode=req.opcode,
            io_req_bits_size=req.size,
            io_req_bits_source=req.source,
            io_req_bits_address=req.address,
            io_req_bits_user_memBackType_MM=_bit(
                "request.mm",
                req.mm,
            ),
            io_req_bits_user_memPageType_NC=_bit(
                "request.nc",
                req.nc,
            ),
            io_req_bits_mask=req.mask,
            io_req_bits_data=req.data,
            io_req_bits_corrupt=_bit(
                "request.corrupt",
                req.corrupt,
            ),
        )
    rsp_valid = _bit(
        "rx_response_valid",
        stimulus.rx_response_valid,
    )
    if (rsp := stimulus.rx_response) is not None:
        values.update(
            io_chi_rx_rsp_valid=rsp_valid,
            io_chi_rx_rsp_bits_srcID=rsp.source,
            io_chi_rx_rsp_bits_opcode=rsp.opcode,
            io_chi_rx_rsp_bits_respErr=rsp.error,
            io_chi_rx_rsp_bits_dbID=rsp.dbid,
            io_chi_rx_rsp_bits_pCrdType=rsp.credit_type,
            io_chi_rx_rsp_bits_traceTag=_bit(
                "rx_response.trace",
                rsp.trace,
            ),
        )
    if (dat := stimulus.rx_data) is not None:
        values.update(
            io_chi_rx_dat_valid=1,
            io_chi_rx_dat_bits_respErr=dat.error,
            io_chi_rx_dat_bits_data=dat.data,
            io_chi_rx_dat_bits_dataCheck=dat.data_check,
            io_chi_rx_dat_bits_poison=dat.poison,
        )
    for name, value in values.items():
        width, _ = PORTS[name]
        if type(value) is not int or not 0 <= value < 1 << width:
            raise ValueError(
                f"{name} requires an unsigned {width}-bit value, got {value!r}"
            )
    return values


def validate_drive_image(image):
    """Return a canonical complete image; never fill missing pins with zero."""
    if not isinstance(image, Mapping):
        raise TypeError("drive image must be a mapping")
    missing = sorted(set(DRIVEN_PORTS) - set(image))
    unexpected = sorted(set(image) - set(DRIVEN_PORTS))
    if missing or unexpected:
        raise ValueError(f"drive image keys: {missing=} {unexpected=}")

    validated = {}
    for name in DRIVEN_PORTS:
        value = image[name]
        width, _ = PORTS[name]
        if type(value) is not int:
            raise TypeError(f"{name} requires an int, got {value!r}")
        if not 0 <= value < 1 << width:
            raise ValueError(
                f"{name} requires an unsigned {width}-bit value, got {value!r}"
            )
        validated[name] = value
    return validated


def reset_image(active):
    """Build the explicit all-input reset image owned by BridgeEnv."""
    if type(active) is not bool:
        raise TypeError("reset requires a bool")
    return {
        name: int(active and name == "reset")
        for name in DRIVEN_PORTS
    }


class InputDriver(SignalDriver):
    """Claim every non-clock input once and drive only complete images."""

    def __init__(self, ports):
        selected = {}
        for name in DRIVEN_PORTS:
            try:
                selected[name] = ports[name]
            except KeyError as exc:
                raise ValueError(f"missing InputDriver field {name}") from exc
        self._inputs = Bundle(
            selected,
            path="mmio_bridge_entry.inputs",
        )
        super().__init__(
            self._inputs.values(),
            name="mmio_bridge_entry.inputs",
        )

    async def __aenter__(self):
        await super().__aenter__()
        try:
            for pin in self._inputs.values():
                pin.AsImmWrite()
        except BaseException:
            self.close()
            raise
        return self

    async def send(self, stimulus):
        """Claim the input bank, apply the complete image and settle comb paths."""
        validated = validate_drive_image(encode(stimulus))
        self._claim()
        self._inputs.drive(validated)
        return await CombStable()
