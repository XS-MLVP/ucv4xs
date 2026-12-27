"""Compare observed MbistPipeFrontend snapshots with the table-driven oracle."""

from typing import Callable, Mapping

from suites.soc.mbist.testbenches.mbist_pipe_frontend.coverage import (
    sample_ack_event,
    sample_pipeline_return_event,
    sample_reset_event,
    sample_response_phase_event,
    sample_route_event,
    sample_selection_event,
    sample_sram_return_event,
    sample_stream_event,
)
from suites.soc.mbist.testbenches.mbist_pipe_frontend.env.bundle import PinSnapshot
from suites.soc.mbist.testbenches.mbist_pipe_frontend.model import (
    SRAM_ENDPOINTS,
    PipelineEndpoint,
    SramEndpoint,
    classify_array,
    expected_direct_read_data,
    expected_pipeline_fields,
    expected_sram_fields,
    mask,
    pipeline_endpoint_for,
    sram_endpoint_for,
)
from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import DownstreamResponse, MbistRequest


UtCheck = Callable[..., None]


def _pipeline_fields(
    snapshot: PinSnapshot,
    index: int,
    fields: tuple[str, ...],
) -> dict[str, int]:
    return {
        field: snapshot.outputs[f"pipeline_{index}_{field}"]
        for field in fields
    }


def _sram_fields(
    snapshot: PinSnapshot,
    index: int,
    fields: tuple[str, ...],
) -> dict[str, int]:
    return {
        field: snapshot.outputs[f"sram_{index}_{field}"]
        for field in fields
    }


def _nonselected_pipeline_rw(
    snapshot: PinSnapshot,
    selected_index: int | None,
) -> dict[str, int]:
    values: dict[str, int] = {}
    for index in range(15):
        if index == selected_index:
            continue
        values[f"pipeline_{index}_re"] = snapshot.outputs[f"pipeline_{index}_readen"]
        values[f"pipeline_{index}_we"] = snapshot.outputs[f"pipeline_{index}_writeen"]
    return values


def _nonselected_sram_rw(
    snapshot: PinSnapshot,
    selected_index: int | None,
) -> dict[str, int]:
    values: dict[str, int] = {}
    for index in range(16):
        if index == selected_index:
            continue
        values[f"sram_{index}_re"] = snapshot.outputs[f"sram_{index}_re"]
        values[f"sram_{index}_we"] = snapshot.outputs[f"sram_{index}_we"]
        values[f"sram_{index}_selectedOH"] = snapshot.outputs[
            f"sram_{index}_selectedOH"
        ]
    return values


class MbistChecker:
    """Use ut_check for all real DUT comparisons and classify observed coverage."""

    def __init__(self, ut_check: UtCheck):
        self.ut_check = ut_check

    def check_reset_control(self, snapshot: PinSnapshot) -> None:
        pipeline_rw = _nonselected_pipeline_rw(snapshot, None)
        sram_rw = {
            key: value
            for key, value in _nonselected_sram_rw(snapshot, None).items()
            if not key.endswith("_selectedOH")
        }
        expected = {
            "mbist_ack": 0,
            "pipeline_req": {f"pipeline_{i}_req": 0 for i in range(15)},
            "pipeline_rw": {key: 0 for key in pipeline_rw},
            "sram_rw": {key: 0 for key in sram_rw},
        }
        actual = {
            "mbist_ack": snapshot.outputs["mbist_ack"],
            "pipeline_req": {
                f"pipeline_{i}_req": snapshot.outputs[f"pipeline_{i}_req"]
                for i in range(15)
            },
            "pipeline_rw": pipeline_rw,
            "sram_rw": sram_rw,
        }
        self.ut_check("M-RESET-CTRL", expected=expected, actual=actual)
        if actual == expected:
            sample_reset_event(reset_control=0, reset_return=0)

    def check_reset_return(self, snapshot: PinSnapshot, fresh_marker: int) -> None:
        expected = {"mbist_outdata": 0}
        actual = {"mbist_outdata": snapshot.outputs["mbist_outdata"]}
        self.ut_check("M-RESET-RETURN", expected=expected, actual=actual)
        if snapshot.outputs["mbist_outdata"] == 0:
            sample_reset_event(reset_control=0, reset_return=0)
        elif snapshot.outputs["mbist_outdata"] == fresh_marker:
            sample_reset_event(reset_control=0, reset_return=1)

    def check_reset_fresh_response(
        self,
        snapshot: PinSnapshot,
        fresh_marker: int,
    ) -> None:
        self.ut_check(
            "M-RESET-RETURN",
            expected={"mbist_outdata": fresh_marker},
            actual={"mbist_outdata": snapshot.outputs["mbist_outdata"]},
        )
        if snapshot.outputs["mbist_outdata"] == fresh_marker:
            sample_reset_event(reset_control=0, reset_return=1)

    def check_pipeline_route(
        self,
        snapshot: PinSnapshot,
        request: MbistRequest,
        endpoint: PipelineEndpoint,
        *,
        matrix_id: str,
    ) -> None:
        expected_fields = expected_pipeline_fields(request, endpoint)
        fields = tuple(expected_fields)
        expected = {
            "target": expected_fields,
            "nonselected": {
                key: 0
                for key in _nonselected_pipeline_rw(snapshot, endpoint.index)
            },
        }
        actual = {
            "target": _pipeline_fields(snapshot, endpoint.index, fields),
            "nonselected": _nonselected_pipeline_rw(snapshot, endpoint.index),
        }
        self.ut_check(matrix_id, expected=expected, actual=actual)
        if actual == expected:
            access_kind = int(request.read_enable) + 2 * int(request.write_enable)
            encode_width = {
                1: 0,
                2: 1,
                8: 2,
                38: 3,
                76: 4,
            }[endpoint.byte_enable_bits]
            sample_route_event(
                route_kind="pipeline",
                pipeline_target=endpoint.index,
                access_kind=access_kind,
                width_case=encode_width,
            )

    def check_sram_route(
        self,
        snapshot: PinSnapshot,
        request: MbistRequest,
        endpoint: SramEndpoint,
        *,
        matrix_id: str,
    ) -> None:
        expected_fields = expected_sram_fields(request, endpoint, selected=True)
        fields = tuple(expected_fields)
        expected = {
            "target": expected_fields,
            "nonselected": {
                key: 0
                for key in _nonselected_sram_rw(snapshot, endpoint.index)
            },
        }
        actual = {
            "target": _sram_fields(snapshot, endpoint.index, fields),
            "nonselected": _nonselected_sram_rw(snapshot, endpoint.index),
        }
        self.ut_check(matrix_id, expected=expected, actual=actual)
        if actual == expected:
            access_kind = int(request.read_enable) + 2 * int(request.write_enable)
            encode_width = {8: 2, 32: 5}[endpoint.mask_bits]
            sample_route_event(
                route_kind="sram",
                sram_target=endpoint.index,
                access_kind=access_kind,
                width_case=encode_width,
            )

    def check_invalid_request(
        self,
        snapshot: PinSnapshot,
        request: MbistRequest,
    ) -> None:
        expected = {
            "pipeline_re": {f"pipeline_{i}_re": 0 for i in range(15)},
            "pipeline_we": {f"pipeline_{i}_we": 0 for i in range(15)},
            "sram_re": {f"sram_{i}_re": 0 for i in range(16)},
            "sram_we": {f"sram_{i}_we": 0 for i in range(16)},
            "mbist_ack": 0,
        }
        actual = {
            "pipeline_re": {
                f"pipeline_{i}_re": snapshot.outputs[f"pipeline_{i}_readen"]
                for i in range(15)
            },
            "pipeline_we": {
                f"pipeline_{i}_we": snapshot.outputs[f"pipeline_{i}_writeen"]
                for i in range(15)
            },
            "sram_re": {
                f"sram_{i}_re": snapshot.outputs[f"sram_{i}_re"]
                for i in range(16)
            },
            "sram_we": {
                f"sram_{i}_we": snapshot.outputs[f"sram_{i}_we"]
                for i in range(16)
            },
            "mbist_ack": snapshot.outputs["mbist_ack"],
        }
        self.ut_check("M-ARRAY-INVALID", expected=expected, actual=actual)
        sample_selection_event(array_domain=2, selector_case=1)

    def check_direct_return(
        self,
        snapshot: PinSnapshot,
        request: MbistRequest,
        response: DownstreamResponse,
    ) -> None:
        endpoint = sram_endpoint_for(request.array)
        expected_value = expected_direct_read_data(request, response)
        self.ut_check(
            "M-SRAM-RETURN",
            expected={"mbist_outdata": expected_value},
            actual={"mbist_outdata": snapshot.outputs["mbist_outdata"]},
        )
        if endpoint is not None and snapshot.outputs["mbist_outdata"] == expected_value:
            sample_sram_return_event(sram_target=endpoint.index)

    def check_pipeline_ack(
        self,
        snapshot: PinSnapshot,
        *,
        expected_ack: int,
        matrix_id: str,
    ) -> None:
        self.ut_check(
            matrix_id,
            expected={"mbist_ack": expected_ack},
            actual={"mbist_ack": snapshot.outputs["mbist_ack"]},
        )

    def record_ack_coverage(
        self,
        snapshot: PinSnapshot,
        *,
        category: int,
    ) -> None:
        sample_ack_event(ack_case=category)

    def record_response_phase(self, category: int) -> None:
        sample_response_phase_event(response_phase=category)

    def record_pipeline_return(self, index: int) -> None:
        sample_pipeline_return_event(pipeline_target=index)

    def record_stream(self, category: int) -> None:
        sample_stream_event(stream_case=category)

    def record_pipeline_access(self, endpoint: PipelineEndpoint, access_kind: int) -> None:
        encode_width = {1: 0, 2: 1, 8: 2, 38: 3, 76: 4}[
            endpoint.byte_enable_bits
        ]
        sample_route_event(
            route_kind="pipeline",
            pipeline_target=endpoint.index,
            access_kind=access_kind,
            width_case=encode_width,
        )

    def record_selection(self, request: MbistRequest) -> None:
        domain = classify_array(request.array, request.all_arrays)
        domain_value = {
            "pipeline": 0,
            "direct_sram": 1,
            "invalid": 2,
            "all": 3,
        }[domain]
        if request.all_arrays:
            selector = 3 if request.request else 2
        elif domain == "invalid":
            selector = 1
        else:
            selector = 0
        sample_selection_event(array_domain=domain_value, selector_case=selector)

    def compare_record(self, matrix_id: str, expected, actual) -> None:
        self.ut_check(matrix_id, expected=expected, actual=actual)
