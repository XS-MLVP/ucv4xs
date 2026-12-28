"""Independent, table-driven candidate model for MbistPipeFrontend.

The table below is a declarative port mapping used only as the current
characterization oracle. It is deliberately not generated from DUT attributes
or internal state. Final architectural credit still requires an external
contract because the supplied documents contain no concrete behavior.
"""

from dataclasses import dataclass

from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import DownstreamResponse, MbistRequest


@dataclass(frozen=True)
class PipelineEndpoint:
    index: int
    low: int
    high: int
    array_bits: int
    byte_enable_bits: int
    address_bits: int
    data_bits: int


@dataclass(frozen=True)
class SramEndpoint:
    index: int
    low: int
    high: int
    data_bits: int
    mask_bits: int


PIPELINE_ENDPOINTS = (
    PipelineEndpoint(0, 0x00, 0x01, 1, 2, 8, 138),
    PipelineEndpoint(1, 0x02, 0x03, 2, 2, 8, 138),
    PipelineEndpoint(2, 0x04, 0x07, 3, 1, 9, 66),
    PipelineEndpoint(3, 0x08, 0x0B, 4, 1, 9, 66),
    PipelineEndpoint(4, 0x0C, 0x0F, 4, 1, 9, 66),
    PipelineEndpoint(5, 0x10, 0x13, 5, 1, 9, 66),
    PipelineEndpoint(6, 0x14, 0x17, 5, 1, 9, 66),
    PipelineEndpoint(7, 0x18, 0x1B, 5, 1, 9, 66),
    PipelineEndpoint(8, 0x1C, 0x1F, 5, 1, 9, 66),
    PipelineEndpoint(9, 0x20, 0x23, 6, 1, 9, 66),
    PipelineEndpoint(10, 0x24, 0xDD, 8, 38, 10, 112),
    PipelineEndpoint(11, 0xDE, 0xDF, 8, 38, 8, 38),
    PipelineEndpoint(12, 0xE0, 0xE1, 8, 76, 8, 76),
    PipelineEndpoint(13, 0xE2, 0xE3, 8, 76, 8, 76),
    PipelineEndpoint(14, 0xE4, 0xE5, 8, 76, 8, 76),
)

SRAM_ENDPOINTS = tuple(
    SramEndpoint(
        index=index,
        low=0xE6 + index,
        high=0xE6 + index,
        data_bits=192 if index >= 14 else 48,
        mask_bits=32 if index >= 14 else 8,
    )
    for index in range(16)
)


def mask(width: int) -> int:
    return (1 << width) - 1


def classify_array(array: int, all_arrays: bool = False) -> str:
    if all_arrays:
        return "all"
    if 0x00 <= array <= 0xE5:
        return "pipeline"
    if 0xE6 <= array <= 0xF5:
        return "direct_sram"
    return "invalid"


def pipeline_endpoint_for(array: int) -> PipelineEndpoint | None:
    for endpoint in PIPELINE_ENDPOINTS:
        if endpoint.low <= array <= endpoint.high:
            return endpoint
    return None


def sram_endpoint_for(array: int) -> SramEndpoint | None:
    for endpoint in SRAM_ENDPOINTS:
        if endpoint.low <= array <= endpoint.high:
            return endpoint
    return None


def expected_pipeline_fields(
    request: MbistRequest,
    endpoint: PipelineEndpoint,
) -> dict[str, int]:
    """Compute the routed field vector for one selected pipeline endpoint."""
    return {
        "array": request.array & mask(endpoint.array_bits),
        "all": int(request.all_arrays),
        "writeen": int(request.write_enable),
        "be": request.byte_enable & mask(endpoint.byte_enable_bits),
        "addr": request.address & mask(endpoint.address_bits),
        "indata": request.write_data & mask(endpoint.data_bits),
        "readen": int(request.read_enable),
        "addr_rd": request.read_address & mask(endpoint.address_bits),
    }


def expected_sram_fields(
    request: MbistRequest,
    endpoint: SramEndpoint,
    selected: bool = True,
) -> dict[str, int]:
    """Compute the direct-SRAM field vector for one request target."""
    if not selected:
        return {
            "addr": 0,
            "addr_rd": 0,
            "re": 0,
            "we": 0,
            "selectedOH": 0,
        }
    return {
        "addr": request.address & mask(8),
        "addr_rd": request.read_address & mask(8),
        "wdata": request.write_data & mask(endpoint.data_bits),
        "wmask": request.byte_enable & mask(endpoint.mask_bits),
        "re": int(request.read_enable),
        "we": int(request.write_enable),
        "selectedOH": 1,
        "array": request.array,
    }


def expected_direct_read_data(request: MbistRequest, response: DownstreamResponse) -> int:
    """Return the directly visible selected-SRAM read data."""
    endpoint = sram_endpoint_for(request.array)
    if endpoint is None or request.all_arrays:
        return 0
    return response.sram_rdata[endpoint.index] & mask(endpoint.data_bits)


def expected_pipeline_control_summary(
    request: MbistRequest,
) -> dict[str, object]:
    """Describe the candidate control distribution without depending on DUT state."""
    domain = classify_array(request.array, request.all_arrays)
    pipeline = pipeline_endpoint_for(request.array) if domain == "pipeline" else None
    sram = sram_endpoint_for(request.array) if domain == "direct_sram" else None
    return {
        "domain": domain,
        "pipeline_index": None if pipeline is None else pipeline.index,
        "sram_index": None if sram is None else sram.index,
        "misselected": domain == "invalid" and bool(request.request),
    }


def expected_protocol_address(address: int) -> int:
    """Return the low eight address bits required by the direct-SRAM surface."""
    return address & 0xFF
