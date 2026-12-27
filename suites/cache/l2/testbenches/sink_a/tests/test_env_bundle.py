"""Self-checks for the native SinkA port boundary."""

import pytest

from suites.cache.l2.testbenches.sink_a.env.bundle import INPUT_PORTS, PORTS, SinkABundle


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_port_binding(sink_a_native_dut):
    """Exercise every generated port through the actual DUT binding."""
    bundle = SinkABundle.bind(sink_a_native_dut)
    assert len(PORTS) == 39
    assert tuple(len(bundle.read_channel(channel)) for channel in ("a", "prefetch", "task")) == (13, 9, 17)
    assert all(
        value == 0
        for channel in ("a", "prefetch", "task")
        for field, value in bundle.read_channel(channel).items()
        if field in ("valid", "ready")
    )


class _PortView:
    """Filter or substitute one generated signal without changing the DUT itself."""

    def __init__(self, xport, absent=None, extra=None, aliases=None):
        self._xport = xport
        self._absent = absent
        self._extra = extra
        self._aliases = aliases or {}
        self._cache = {}

    def GetKeys(self):
        keys = tuple(key for key in self._xport.GetKeys() if key != self._absent)
        return keys + ((self._extra,) if self._extra is not None else ())

    def Get(self, name):
        target = "io_a_valid" if name == self._extra else self._aliases.get(name, name)
        if target not in self._cache:
            self._cache[target] = self._xport.Get(target)
        return self._cache[target]


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("absent,extra,aliases,diagnostic", [
    ("io_prefetchReq_bits_cdpPfDepth", None, None,
     "missing SinkA ports.*io_prefetchReq_bits_cdpPfDepth"),
    ("io_a_bits_echo_isKeyword", None, None,
     "missing SinkA ports.*io_a_bits_echo_isKeyword"),
    ("io_task_bits_isKeyword", None, None,
     "missing SinkA ports.*io_task_bits_isKeyword"),
    (None, "io_unexpected", None, "unexpected SinkA ports.*io_unexpected"),
    (None, None, {"io_a_bits_address": "io_a_valid"},
     "io_a_bits_address: width 1, expected 48"),
    (None, None, {"io_a_valid": "io_task_valid"},
     "io_a_valid: wrong direction, expected input"),
    (None, None, {"io_a_bits_echo_isKeyword": "io_a_bits_user_needHint"},
     "duplicate SinkA port binding: io_a_bits_echo_isKeyword reuses io_a_bits_user_needHint"),
], ids=["missing-old-field", "missing-a-isKeyword", "missing-task-isKeyword", "extra",
        "width", "direction", "duplicate"])
def test_bundle_rejects_bad_port_metadata(sink_a_native_dut, absent, extra, aliases, diagnostic):
    with pytest.raises(ValueError, match=diagnostic):
        SinkABundle(_PortView(sink_a_native_dut.GetXPort(), absent, extra, aliases))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_input_claim_is_unique_and_revoked(sink_a_native_dut):
    bundle = SinkABundle.bind(sink_a_native_dut)
    assert bundle is SinkABundle.bind(sink_a_native_dut)
    with bundle.claim_inputs("first owner") as write:
        with pytest.raises(RuntimeError, match="input claim conflict: second owner vs first owner"):
            with bundle.claim_inputs("second owner"):
                pytest.fail("conflicting input owner entered")
    with pytest.raises(RuntimeError, match="input claim is inactive: first owner"):
        write({})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_input_window_is_complete_and_exact(sink_a_native_dut):
    bundle = SinkABundle.bind(sink_a_native_dut)
    with bundle.claim_inputs("window validation") as write:
        with pytest.raises(ValueError, match="SinkA input window: missing.*io_a_bits_echo_isKeyword"):
            write({})

        extra = dict.fromkeys(INPUT_PORTS, 0)
        extra["io_unexpected"] = 0
        with pytest.raises(ValueError, match="extra.*io_unexpected"):
            write(extra)

        oversized = dict.fromkeys(INPUT_PORTS, 0)
        oversized["io_a_bits_echo_isKeyword"] = 2
        with pytest.raises(ValueError, match="io_a_bits_echo_isKeyword: 2 does not fit 1 bits"):
            write(oversized)

        boolean = dict.fromkeys(INPUT_PORTS, 0)
        boolean["io_a_bits_echo_isKeyword"] = True
        with pytest.raises(ValueError, match="io_a_bits_echo_isKeyword: True does not fit 1 bits"):
            write(boolean)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_driver_claim_survives_env_fixture_setup(sink_a_env, sink_a_native_dut):
    with pytest.raises(RuntimeError, match="input claim conflict: second owner vs sink_a window driver"):
        with SinkABundle.bind(sink_a_native_dut).claim_inputs("second owner"):
            pytest.fail("runtime input owner was bypassed")
