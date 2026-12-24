"""DUT environment package for IssueQueueFaluFmulFcvtFcmp.

This package is the single environment entry point declared in
``workspace.json``. Responsibility split:

* ``env.bundle`` — validates the real exported pin inventory (245 pins:
  195 input / 50 output) and binds channel-shaped Toffee ``Bundle`` views with
  direction/width/ownership checks. Missing pins, duplicate assignment and
  driver claim conflicts raise instead of being zero-filled.
* ``env.transactions`` — strict producer-side transaction types and field
  validation; offer/accepted/issue/response/completion/cancel stay distinct.
* ``env.checker`` — input-history oracle and same-cycle comparisons.
* ``env.iss_queue_env`` — one owning environment, single Execution, one driver
  per input group and one sampling monitor.

The bundle layer observes the accepted design spec residuals rather than
narrowing them: raw ``srcType[3]``, ``lastUop`` and ``srcState`` are not
exported, entry-staging/slot/age state is only indirectly visible, and response
phase / busy-mask / fuType / ldCancel channel semantics stay ``open`` in the
design and verification specs.
"""

from .bundle import (
    ALL_GROUPS,
    INPUT_GROUPS,
    OUTPUT_GROUPS,
    ClaimRegistry,
    ClaimConflict,
    IssueQueueBundles,
    verify_inventory,
)
from .checker import CheckFailure, QueueChecker
from .iss_queue_env import EnvError, EnvResult, IssueQueueEnv
from .transactions import (
    CancelInjection,
    CycleSnapshot,
    EnqTransaction,
    EnqValidationError,
    ResponseInjection,
    make_enq_fields,
    validate_enq_fields,
)

__all__ = [
    "ALL_GROUPS",
    "INPUT_GROUPS",
    "OUTPUT_GROUPS",
    "ClaimRegistry",
    "ClaimConflict",
    "IssueQueueBundles",
    "verify_inventory",
    "CheckFailure",
    "QueueChecker",
    "EnvError",
    "EnvResult",
    "IssueQueueEnv",
    "CycleSnapshot",
    "EnqTransaction",
    "EnqValidationError",
    "ResponseInjection",
    "CancelInjection",
    "make_enq_fields",
    "validate_enq_fields",
]
