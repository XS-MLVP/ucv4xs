"""Checker helpers for IssueQueueAluI2fBrhNjmp real-DUT observations."""

from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import CycleSnapshot, IssueRequest, legal_deq_port


def check_value(ut_check, mapping_id: str, expected: Any, actual: Any) -> None:
    """Compare one independent expected value with the DUT observation."""
    ut_check(mapping_id, expected=expected, actual=actual)


def check_accepted(ut_check, mapping_id: str, snapshot: CycleSnapshot, port: int, expected: bool) -> None:
    check_value(ut_check, mapping_id, expected=bool(expected), actual=snapshot.accepted(port))


def check_no_deq(ut_check, mapping_id: str, snapshot: CycleSnapshot, port: int) -> None:
    actual = snapshot.deq0_valid if port == 0 else snapshot.deq1_valid
    check_value(ut_check, mapping_id, expected=0, actual=actual)


def expected_identity(request: IssueRequest) -> Tuple[int, int, int]:
    return (request.rob_idx, request.rob_flag, request.rob_is_former)


def observed_identity(observation: Mapping[str, Any]) -> Tuple[int, int, int]:
    return (
        int(observation.get("rob_idx", 0)),
        int(observation.get("rob_flag", 0)),
        int(observation.get("rob_is_former", 0)),
    )


def expected_deq_fields(port: int, request: IssueRequest) -> Dict[str, int]:
    expected: Dict[str, int] = {
        "robIdx_value": request.rob_idx,
        "robIdx_flag": request.rob_flag,
        "robIdx_isFormer": request.rob_is_former,
        "chanelIdx": request.channel_idx,
        "fuType": request.fu_type,
        "rcIdx_0": request.reg_cache_idx_0,
        "rcIdx_1": request.reg_cache_idx_1,
    }
    if port == 0:
        expected.update(
            {
                "rfWen": request.rf_wen,
                "fpWen": request.fp_wen,
                "pdest": request.pdest,
            }
        )
    else:
        expected.update(
            {
                "ftqIdx_flag": request.ftq_ptr_flag,
                "ftqIdx_value": request.ftq_ptr_value,
                "ftqOffset": request.ftq_offset,
            }
        )
    return expected


def observed_deq_fields(port: int, observation: Mapping[str, Any]) -> Dict[str, int]:
    fields = observation.get("fields", {})
    expected = expected_deq_fields(port, _dummy_request(port))
    return {key: int(fields.get(key, -1)) for key in expected}


def _dummy_request(port: int) -> IssueRequest:
    from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import FU_ALU, FU_BRH

    return IssueRequest(rob_idx=0, fu_type=FU_ALU if port == 0 else FU_BRH)


def expected_og1_fields(port: int, request: IssueRequest) -> Dict[str, int]:
    common = {
        "fuOpType": request.fu_op_type,
        "selImm": request.sel_imm,
        "psrc_0": request.psrc_0,
        "psrc_1": request.psrc_1,
    }
    if port == 0:
        return {
            **common,
            "imm": request.imm,
            "frm": request.frm,
            "fflagsWen": request.fflags_wen,
        }
    return {
        **common,
        "imm": request.imm & 0xFFFFF,
        "isRVC": request.is_rvc,
        "predTaken": request.pred_taken,
        "rasAction": request.ras_action,
    }


def observed_og1_fields(port: int, observation: Mapping[str, Any]) -> Dict[str, int]:
    return {
        key: int(value)
        for key, value in observation.get("og1", {}).items()
    }


def check_deq_payload(
    ut_check,
    mapping_id: str,
    half_id: str,
    port: int,
    request: IssueRequest,
    observation: Mapping[str, Any],
) -> None:
    """Compare deqDelay and deqOg1Payload fields for one real issue beat."""
    if legal_deq_port(request.fu_type) != port:
        raise ValueError(
            f"request fuType {request.fu_type:#x} cannot legally issue on deq{port}"
        )
    expected = expected_deq_fields(port, request)
    actual = {
        key: int(observation.get("fields", {}).get(key, -1)) for key in expected
    }
    ut_check(mapping_id, expected=expected, actual=actual)

    expected_og1 = expected_og1_fields(port, request)
    actual_og1 = {
        key: int(observation.get("og1", {}).get(key, -1)) for key in expected_og1
    }
    ut_check(half_id, expected=expected_og1, actual=actual_og1)


def check_issue_identity(
    ut_check,
    mapping_id: str,
    expected: IssueRequest,
    observation: Mapping[str, Any],
) -> None:
    ut_check(
        mapping_id,
        expected=expected_identity(expected),
        actual=observed_identity(observation),
    )


def check_issue_sequence(
    ut_check,
    mapping_id: str,
    expected: Sequence[Tuple[int, int, int]],
    actual: Sequence[Tuple[int, int, int]],
) -> None:
    ut_check(mapping_id, expected=list(expected), actual=list(actual))


def check_valid_counts(
    ut_check,
    mapping_id: str,
    expected: Tuple[int, int],
    actual: Tuple[int, int],
) -> None:
    ut_check(mapping_id, expected=expected, actual=actual)


def check_busy_window(
    ut_check,
    mapping_id: str,
    expected: Sequence[int],
    actual: Sequence[int],
) -> None:
    ut_check(mapping_id, expected=list(expected), actual=list(actual))


def check_wakeup_fields(
    ut_check,
    mapping_id: str,
    expected: Mapping[str, int],
    wakeup_fields: Mapping[str, int],
) -> None:
    actual = {key: int(wakeup_fields.get(key, -1)) for key in expected}
    ut_check(mapping_id, expected=dict(expected), actual=actual)


def check_unique_issued_once(
    ut_check,
    mapping_id: str,
    observations: Sequence[Mapping[str, Any]],
) -> None:
    ids = [observed_identity(obs) for obs in observations if obs]
    ut_check(mapping_id, expected=len(set(ids)), actual=len(ids))
