"""FpRegFile environment entry point.

The native factory, the real-port Bundle map and the transaction environment
live here so the root pytest fixture has one construction path.  ``env`` (the
pytest fixture) owns a fresh real DUT, one ``Execution`` and its driver/monitor.
The transaction API exposes emit/produce, accept, response and finish/end
phases instead of raw pin writes.
"""

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFpRegFile = _ucv_load_dut_class('fp_reg_file')

from suites.backend.fp_region.testbenches.fp_reg_file.env.fpregfile import FpRegFileEnv
from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import (
    ReadRequest,
    ReadResponse,
    TransactionContractError,
    WriteRequest,
    coerce_read_request,
    coerce_write_request,
)

DEFAULT_SEED = 1


def build_native_dut(seed=DEFAULT_SEED):
    """Build the real compiled FpRegFile DUT with the requested seed.

    ``DUTFpRegFile`` forwards positional arguments to the native
    ``DutUnifiedBase`` constructor. Its ``std::vector<std::string>`` overload
    accepts the xspcomm command line tokens, so the seed is supplied as
    ``--seed <value>``. The caller owns the returned instance and must call
    ``Finish()``.
    """
    return DUTFpRegFile(["--seed", str(seed)])


__all__ = [
    "DEFAULT_SEED",
    "FpRegFileEnv",
    "ReadRequest",
    "ReadResponse",
    "TransactionContractError",
    "WriteRequest",
    "build_native_dut",
    "coerce_read_request",
    "coerce_write_request",
]
