"""Independent expected-value helpers for IssueQueueStdMoud snapshots."""

from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest


def data_source_for(request: IssueRequest) -> int:
    """Derive DataSource encoding without reading DUT internals."""
    if (request.src_type & 0b0001) and request.psrc == 0:
        return 0
    if request.src_type == 0:
        return 4
    return 8


def rf_bank_reads(request: IssueRequest):
    """Derive the four register-file bank enables from source kind and psrc."""
    source = data_source_for(request)
    enabled = bool(request.src_type & 0b0001) and bool(source & 0b1000)
    bank = request.psrc & 0b11
    return tuple(int(enabled and bank == index) for index in range(4))


def load_dependency_for(request: IssueRequest):
    """The fixed config ages the enqueued dependency through two one-bit shifts."""
    return tuple(((value & 1) << 2) & 0b11 for value in (request.load_dep_0, request.load_dep_1, request.load_dep_2))


def expected_payload(request: IssueRequest, *, expect_lrq: bool = True):
    """Return the observable deq/LRQ fields expected for an immediate issue."""
    source = data_source_for(request)
    banks = rf_bank_reads(request)
    return {
        "rob_flag": request.rob_flag,
        "rob_value": request.rob_value,
        "rob_former": request.rob_former,
        "channel": request.channel,
        "fu_type": request.fu_type,
        "rc_idx": request.reg_cache_idx,
        "fu_op_type": request.fu_op_type,
        "is_rvc": request.is_rvc,
        "psrc": request.psrc,
        "sq_first": request.sq_first,
        "sq_second": request.sq_second,
        "sq_value": request.sq_value,
        "data_source": source,
        "exu_source": 0,
        "rf_bank_0": banks[0],
        "rf_bank_1": banks[1],
        "rf_bank_2": banks[2],
        "rf_bank_3": banks[3],
        "fp_read": int(bool(request.src_type & 0b0010) and bool(source & 0b1000)),
        "load_dep": load_dependency_for(request),
        "lrq_valid": int(expect_lrq),
        "lrq_sq_first": request.sq_first,
        "lrq_sq_second": request.sq_second,
        "lrq_sq_value": request.sq_value,
    }


def project(actual, expected):
    """Project an actual field map onto the independently specified keys."""
    return {key: actual[key] for key in expected}
