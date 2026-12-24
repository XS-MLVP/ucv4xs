"""Transaction environment for ``IssuePipeFaluFmulFdiv``.

The real native DUT fixture is registered in the project-root ``conftest.py``.
This package hosts the environment layering for the DUT:

* :mod:`env.bundle` - the single port-mapping owner.  It binds every logical
  channel to the real exported pins and validates field presence, direction,
  width and unique ownership.  A missing field, a direction/width mismatch or a
  duplicate pin claim raises ``BundleContractError``; nothing is silently
  zero-filled.
* :mod:`env.driver` - the single-cycle ``issue0.req`` payload and driver.
* :mod:`env.monitor` - the one immutable edge snapshot and coverage recorder.
* :mod:`env.checker` - the independent input-history / invariant checker.
* :mod:`env.agent` - ``IssuePipeEnv``, the transaction-facing environment that
  owns the single clock-advancing ``Execution`` path.

The package intentionally contains no stubbed method bodies: only real, working
helpers are added as the environment is built.
"""

from .agent import IssuePipeEnv, Transaction
from .bundle import BundleContractError, DutPorts, PortSpec
from .checker import CheckerError, IssuePipeChecker
from .driver import (
    DEFAULT_REQUIRED_FIELDS,
    Issue0Request,
    RequestContractError,
    build_issue_driver,
    build_request,
    default_values,
)
from .monitor import CoverageRecorder, flatten

__all__ = [
    "BundleContractError",
    "CheckerError",
    "CoverageRecorder",
    "DEFAULT_REQUIRED_FIELDS",
    "DutPorts",
    "Issue0Request",
    "IssuePipeChecker",
    "IssuePipeEnv",
    "PortSpec",
    "RequestContractError",
    "Transaction",
    "build_issue_driver",
    "build_request",
    "default_values",
    "flatten",
]
