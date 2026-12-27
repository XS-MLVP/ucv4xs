"""Single-owner stimulus driver for the request, reset, and response inputs."""

from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import DownstreamResponse, MbistRequest

from .bundle import INPUT_SCHEMA, PortBinding


IDLE_REQUEST = {
    "mbist_array": 0,
    "mbist_all": 0,
    "mbist_req": 0,
    "mbist_writeen": 0,
    "mbist_be": 0,
    "mbist_addr": 0,
    "mbist_indata": 0,
    "mbist_readen": 0,
    "mbist_addr_rd": 0,
}
IDLE_DOWNSTREAM = {
    key: 0 for key in DownstreamResponse().to_input_values()
}


class StimulusDriver:
    """Own every non-clock input and drive values without stepping the clock.

    The DUT has no request-ready signal and exposes held downstream response
    levels, so request hold/remove and response-level control remain explicit
    transaction operations. Tests never access these pin bundles directly.
    """

    def __init__(self, binding: PortBinding):
        self.binding = binding
        owned = (
            binding.reset_inputs,
            binding.request_inputs,
            binding.downstream_inputs,
        )
        self._owned = owned
        for bundle in owned:
            for pin in bundle.values():
                pin.AsImmWrite()
        self.drive_reset(False)
        self.drive_request_idle()
        self.drive_response(DownstreamResponse())

    def drive_reset(self, asserted: bool) -> None:
        self.binding.reset_inputs.drive({"reset": int(asserted)})

    def drive_request(self, request: MbistRequest) -> None:
        self.binding.request_inputs.drive(request.to_input_values())

    def drive_request_idle(self) -> None:
        self.binding.request_inputs.drive(IDLE_REQUEST)

    def clear_request(self) -> None:
        self.binding.request_inputs.drive({"mbist_req": 0})

    def drive_response(self, response: DownstreamResponse) -> None:
        values = response.to_input_values()
        self.binding.downstream_inputs.drive(
            {key: values[key] for key in IDLE_DOWNSTREAM}
        )

    def idle_all(self) -> None:
        self.drive_reset(False)
        self.drive_request_idle()
        self.drive_response(DownstreamResponse())

    def owned_input_count(self) -> int:
        return len(INPUT_SCHEMA)
