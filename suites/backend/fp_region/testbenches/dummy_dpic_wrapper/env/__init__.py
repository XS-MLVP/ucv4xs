"""DUT environment package for DummyDPICWrapper_PhyFpRegState.

The registered environment path is anchored here.  The port bundle and its
ownership contract live in :mod:`env.bundle`; the transaction types, unique-pin
driver, rising-edge monitor, checker and root environment own the interaction
with the same native DUT package.
"""

from .bundle import (  # noqa: F401
    COREID_PIN,
    EXPECTED_PIN_COUNT,
    PORT_SPECS,
    PhyFpRegBundle,
    PortOwnership,
    REQUIRED_PINS,
    VALUE_PINS,
    build_bundle,
)
from .checker import (  # noqa: F401
    EdgeResult,
    PhyFpRegChecker,
    RunSummary,
)
from .driver import PhyFpRegDriver  # noqa: F401
from .environment import EnvironmentError, PhyFpRegEnvironment  # noqa: F401
from .monitor import (  # noqa: F401
    DpiBoundaryMonitor,
    PhyFpRegMonitor,
)
from .transactions import (  # noqa: F401
    STIMULUS_FIELDS,
    Acceptance,
    DpiBoundaryObservation,
    DpiCall,
    Emission,
    PinSnapshot,
    Stimulus,
    TransactionError,
)

__all__ = [
    "COREID_PIN",
    "DpiBoundaryMonitor",
    "DpiBoundaryObservation",
    "DpiCall",
    "Acceptance",
    "EXPECTED_PIN_COUNT",
    "EdgeResult",
    "Emission",
    "EnvironmentError",
    "PORT_SPECS",
    "PhyFpRegBundle",
    "PhyFpRegChecker",
    "PhyFpRegDriver",
    "PhyFpRegEnvironment",
    "PhyFpRegMonitor",
    "PinSnapshot",
    "PortOwnership",
    "REQUIRED_PINS",
    "RunSummary",
    "STIMULUS_FIELDS",
    "Stimulus",
    "TransactionError",
    "VALUE_PINS",
    "build_bundle",
]
