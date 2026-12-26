"""DCacheEccDetect verification environment package.

The environment connects to the real native DUT package in dut/DCacheEccDetect.
It provides the verified Bundle port map with unique ownership checks
(env/bundle.py), the exclusive combinational input driver (env/driver.py),
the single-consumer output monitor (env/monitor.py) and the root environment
agent (env/agent.py). The Bundle never creates a Python DUT substitute: it
binds the actual exported XData ports io_encoded[21:0], io_valid,
io_errorMask[15:0], io_correctable and io_uncorrectable and rejects missing
fields, width/direction mismatches and duplicate drive/claim conflicts instead
of silently zero-filling.
"""

from .bundle import (
    ALL_PORTS,
    DCacheEccDetectBundle,
    INPUT_PORTS,
    OUTPUT_PORTS,
    PORT_MAP,
    PORT_SPECS,
    Bundle,
    BundleNotBoundError,
    DirectionMismatchError,
    DutSnapshot,
    MissingPortError,
    OwnershipConflictError,
    PortClaim,
    PortSpec,
    UnexpectedPortError,
    UnknownPortError,
    WidthMismatchError,
)
from .driver import DCacheEccDetectDriver, DriverStats
from .monitor import DCacheEccDetectMonitor, MonitorStats
from .agent import DCacheEccDetectEnv, EnvStats

__all__ = [
    "ALL_PORTS",
    "DCacheEccDetectBundle",
    "DCacheEccDetectDriver",
    "DCacheEccDetectEnv",
    "DCacheEccDetectMonitor",
    "DriverStats",
    "EnvStats",
    "INPUT_PORTS",
    "MonitorStats",
    "OUTPUT_PORTS",
    "PORT_MAP",
    "PORT_SPECS",
    "Bundle",
    "BundleNotBoundError",
    "DirectionMismatchError",
    "DutSnapshot",
    "MissingPortError",
    "OwnershipConflictError",
    "PortClaim",
    "PortSpec",
    "UnexpectedPortError",
    "UnknownPortError",
    "WidthMismatchError",
]
