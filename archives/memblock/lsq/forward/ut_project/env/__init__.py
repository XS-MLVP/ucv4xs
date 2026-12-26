"""ForwardModule environment package.

Exports the real native DUT wrapper, the ownership-checked port Bundle,
single-owner input driver, immutable cycle monitor and transaction environment.
"""

from dut.ForwardModule import DUTForwardModule

from .agent import (
    BaselineNotDrainedError,
    EnvironmentStateError,
    ForwardModuleEnvironment,
    TransactionTimeoutError,
    classify_pipe_outcome,
)
from .bundle import (
    BundleClaimError,
    BundleDirectionError,
    BundleMissingPortError,
    BundlePortError,
    BundleUnknownPortError,
    BundleWidthError,
    ForwardModuleBundle,
    PortOwnership,
    PortSpec,
    bind_forward_bundle,
)
from .driver import ForwardInputDriver
from .monitor import ForwardCycleMonitor

__all__ = [
    "DUTForwardModule",
    "ForwardModuleBundle",
    "ForwardModuleEnvironment",
    "ForwardInputDriver",
    "ForwardCycleMonitor",
    "PortOwnership",
    "PortSpec",
    "BundlePortError",
    "BundleMissingPortError",
    "BundleUnknownPortError",
    "BundleWidthError",
    "BundleDirectionError",
    "BundleClaimError",
    "bind_forward_bundle",
    "EnvironmentStateError",
    "BaselineNotDrainedError",
    "TransactionTimeoutError",
    "classify_pipe_outcome",
]
