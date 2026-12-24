"""Root pytest fixtures for the Rename Toffee UT project.

This file is the single fixture registration point declared by
`ut_project/workspace.json` (`"fixtures": "conftest.py"`).  Every test gets its own
real native `DUTRename` instance: constructed (with the requested seed wired into
the native simulator argv), registered with Toffee, reset, and finished exactly
once.  No Python stand-in is returned to tests.

Native identity and source of the wiring
----------------------------------------
* `ut_project/dut/Rename/__init__.py` line 15 exports `DUTRename`; its
  `__init__(self, *args, **kwargs)` forwards positional arguments to
  `DutUnifiedBase(*args)`.  There is no `seed` keyword in the generated wrapper.
* `ut_project/dut/Rename/libUT_Rename.py` class `DutUnifiedBase` exposes
  `__init__(self, *args)` -> `new_DutUnifiedBase(*args)`; the C++ header records
  the constructor overloads `DutUnifiedBase(int argc, char **argv)`,
  `DutUnifiedBase(char *filename, int argc, char **argv)`,
  `DutUnifiedBase(std::initializer_list<const char *>)` and
  `DutUnifiedBase(std::vector<std::string>)`.
* Therefore the requested seed is passed as a real simulator argv entry
  (`+verilator+seed+<n>`) through the native constructor.  `xspcomm.XSeed()` is
  additionally called so the xspcomm RNG uses the same request.  The values are
  recorded on `dut.toffee_seed_wiring` for diagnosis only: a successful native
  construction/step is evidence that the argv was accepted, not proof that the
  seed changed an observable stimulus.
* Build identity used by this fixture is the already verified receipt
  `results/build-20261206T112543Z-bac885f1/build.json` (top=Rename,
  package=dut/Rename, package_files["__init__.py"] =
  66e677c69343d5467e6cc78a5e6821a98718055f33e413de31e0000c2ad2f65f).

Release order owned by this fixture
-----------------------------------
Components/Execution, then the clock Backend, then the native DUT.  Environments
close their Execution/Backend before this fixture's finalizer runs (pytest tears a
dependent fixture down first).  A component that must be released explicitly can
register a closer with `native_dut.toffee_register_cleanup(close_fn)`; registered
closers run in reverse order before `Finish()`.
"""

from __future__ import annotations

import os
import sys
import warnings

import pytest

# The verified native package declares its own loader/toolchain RUNPATH.  Make
# sure pytest itself starts under that loader before any test imports it; this
# is a no-op when the current process already loads the native library.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suites.backend.ctrl.testbenches.rename.env.runtime import ensure_native_loader  # noqa: E402

ensure_native_loader()

# ---------------------------------------------------------------------------
# Seed plumbing
# ---------------------------------------------------------------------------

DEFAULT_SEED = 1
MAX_SEED = 0xFFFFFFFF
_SEED_OPTIONS = ("--seed", "--toffee-seed")
# RunToffee(seed=...) reaches pytest through the ToffeeUT plugin's own option.
# It is registered by the plugin, so it is read here but never added below.
_FRAMEWORK_SEED_OPTION = "--toffee-ut-seed"


def pytest_addoption(parser):
    """Expose the seed option unless the Toffee/pytest plugin already did."""
    for option in _SEED_OPTIONS:
        try:
            parser.addoption(
                option,
                action="store",
                type=int,
                default=None,
                help="Native simulation seed forwarded to the DUT constructor.",
            )
        except ValueError:
            # The option string is already registered by the framework plugin.
            pass


def validate_seed(value):
    """Return an integer seed in the native domain or raise ValueError."""
    if isinstance(value, bool):
        raise ValueError(f"seed must be an integer, got bool {value!r}")
    try:
        seed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"seed must be an integer, got {value!r}") from exc
    if seed < 0 or seed > MAX_SEED:
        raise ValueError(f"seed {seed} is outside the native range 0..{MAX_SEED}")
    return seed


def requested_seed(config=None):
    """Resolve the RunToffee/pytest seed request, then env, then template default."""
    if config is not None:
        # The framework option carries RunToffee(seed=...); the local options
        # remain a fallback for direct pytest --seed runs.
        for option in (_FRAMEWORK_SEED_OPTION,) + _SEED_OPTIONS:
            try:
                value = config.getoption(option)
            except (ValueError, KeyError):
                continue
            if value is not None:
                return validate_seed(value)
    for variable in ("TOFFEE_SEED", "TOFFEE_UT_SEED"):
        value = os.environ.get(variable)
        if value not in (None, ""):
            return validate_seed(value)
    return DEFAULT_SEED


def native_seed_argv(seed):
    """Build the real simulator argument vector carrying the requested seed.

    The first entry is the argv[0] placeholder expected by
    `DutUnifiedBase(int argc, char **argv)`; Verilator consumes the plusarg.
    """
    seed = validate_seed(seed)
    return ["toffee-native-dut", f"+verilator+seed+{seed}"]


def _seed_xspcomm(seed):
    """Seed xspcomm's native RNG through its real binding, or report why not."""
    try:
        from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
        from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm_attr as _ucv_load_xspcomm_attr
        XSeed = _ucv_load_xspcomm_attr('rename', 'XSeed')
    except Exception as exc:  # pragma: no cover - only reached on broken package
        return f"unavailable: {type(exc).__name__}: {exc}"
    XSeed(seed)
    return "dut.Rename.xspcomm.XSeed"


# ---------------------------------------------------------------------------
# Registration / construction / reset / cleanup
# ---------------------------------------------------------------------------


def _install_finish_guard(dut):
    """Make `Finish()` idempotent so the generated `__del__` cannot finish twice."""
    original = dut.Finish

    def finish_once(*args, **kwargs):
        if getattr(dut, "_toffee_finish_done", False):
            return None
        dut._toffee_finish_done = True
        return original(*args, **kwargs)

    dut.Finish = finish_once


def build_native_dut(seed):
    """Construct the real DUTRename with the requested seed on the native argv."""
    seed = validate_seed(seed)
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
    DUTRename = _ucv_load_dut_class('rename')

    argv = native_seed_argv(seed)
    wiring = {
        "requested_seed": seed,
        "native_argv": list(argv),
        "xsp_seed": _seed_xspcomm(seed),
    }
    try:
        dut = DUTRename(list(argv))
        wiring["constructor"] = "DUTRename(list(argv))"
    except TypeError as list_error:
        try:
            dut = DUTRename(*argv)
            wiring["constructor"] = "DUTRename(*argv)"
        except TypeError:
            raise RuntimeError(
                "DUTRename refused the native seed argv in both supported forms; "
                f"requested_seed={seed}, argv={argv!r}"
            ) from list_error

    dut.toffee_seed = seed
    dut.toffee_native_argv = list(argv)
    dut.toffee_seed_wiring = wiring
    dut.toffee_cleanups = []
    dut._toffee_finish_done = False
    _install_finish_guard(dut)
    return dut


def reset_native_dut(dut, cycles=4):
    """Reset the freshly built DUT on its real clock before the test body runs."""
    last_error = None
    for clock_name in ("clock", "clk"):
        try:
            dut.InitClock(clock_name)
            break
        except KeyError as exc:
            last_error = exc
    else:
        raise RuntimeError(f"no clock pin found on DUTRename: {last_error}")
    dut.reset.value = 1
    dut.Step(cycles)
    dut.reset.value = 0
    dut.Step(1)


def _run_registered_cleanups(dut):
    errors = []
    for closer in reversed(list(getattr(dut, "toffee_cleanups", []))):
        try:
            closer()
        except BaseException as exc:  # keep every cleanup error for the report
            errors.append(exc)
    return errors


def _record_cleanup_error(request, text):
    """Keep an independent cleanup error without overwriting a body failure."""
    node = request.node
    try:
        node.add_report_section("teardown", "toffee cleanup error", text)
    except Exception:
        pass
    try:
        node.user_properties.append(("toffee_cleanup_error", text))
    except Exception:
        pass
    warnings.warn(f"Toffee cleanup failed after body failure: {text}", RuntimeWarning)


def _teardown(request, dut):
    """Release components/backend (registered closers), then finish the DUT once."""
    call_failed = bool(getattr(getattr(request.node, "rep_call", None), "failed", False))
    errors = _run_registered_cleanups(dut)
    try:
        dut.Finish()
    except BaseException as exc:
        errors.append(exc)
    if not errors:
        return
    text = "; ".join(f"{type(exc).__name__}: {exc}" for exc in errors)
    if call_failed:
        _record_cleanup_error(request, text)
        return
    raise RuntimeError(f"Toffee teardown failed: {text}") from errors[0]


# ---------------------------------------------------------------------------
# pytest hook: remember the body outcome for the fixture finalizer
# ---------------------------------------------------------------------------


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, "rep_" + report.when, report)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def rename__toffee_seed(request):
    """The seed requested by this RunToffee invocation (template default: 1)."""
    return requested_seed(request.config)



@pytest.hookimpl(tryfirst=True)

def declare_native_seed(request, seed):
    """Declare the native seed on the pytest item for the ToffeeUT receipt.

    The ToffeeUT evidence plugin copies the item property
    `toffee_ut_seed` into each case's `declared_native_seed` field.  The
    value must be the seed the fixture actually passed to the native
    constructor; it is a declaration, not proof that the native RNG changed
    an observable stimulus.
    """
    seed = validate_seed(seed)
    pair = ("toffee_ut_seed", seed)
    properties = getattr(request.node, "user_properties", None)
    if properties is not None and pair not in properties:
        properties.append(pair)


@pytest.fixture
def rename__native_dut(request, rename__toffee_seed, toffee_register_dut):
    """Create, register, reset and finish one real native DUT per test."""
    toffee_seed = rename__toffee_seed
    dut = build_native_dut(toffee_seed)
    declare_native_seed(request, dut.toffee_seed)
    try:
        toffee_register_dut(dut)
        reset_native_dut(dut)
    except BaseException:
        # Setup/registration failure is not a reason to leak the native instance.
        try:
            dut.Finish()
        except BaseException:
            pass
        raise
    yield dut
    _teardown(request, dut)


@pytest.fixture
def rename__dut(rename__native_dut):
    """Short alias for scenarios that only need the DUT."""
    native_dut = rename__native_dut
    return native_dut


@pytest.fixture
async def rename__env(rename__native_dut):
    """Open the single Rename transaction environment for one test.

    The fixture owns the only Execution/clock backend used by the test body. It
    yields the environment after the backend, driver and same-edge monitor are
    running, and closes them on exit without re-resetting the DUT or injecting
    any dummy response. See env/environment.py for the obligations and the list
    of egress fields that are intentionally not yet checked.
    """
    native_dut = rename__native_dut
    from suites.backend.ctrl.testbenches.rename.env.environment import RenameEnvironment

    environment = RenameEnvironment(native_dut)
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
