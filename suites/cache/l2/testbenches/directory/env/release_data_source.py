"""Read the two qualified ordinary readbacks from the paired parent captures."""

from bisect import bisect_left
from hashlib import sha256
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.directory.transactions import ACQUIRE_BLOCK_REQ_SOURCE_3, Read


_SOURCE_DIR = historical_path("l2", "directory") / "operator_inputs/directory-dataerr-20261222"
_WAVE_HASHES = {
    "data0": "489993eff60671b8d6ba4a5bbc6358b4ee9765ac9a735ab7d6e7fbcf64460ab5",
    "data1": "7db80c5fc2cb565471437dadaa834a9448610c2d7d2532833ab727467a2671ed",
}
_SLICE = "TOP.l2top_top.L2Top.inner_l2cache.slices_0."
_READ_FIELDS = (
    "valid", "ready", "bits_set", "bits_tag", "bits_wayMask",
    "bits_replacerInfo_channel", "bits_replacerInfo_opcode", "bits_replacerInfo_reqSource",
    "bits_replacerInfo_refill_prefetch", "bits_refill", "bits_cmoAll",
)


def load_release_data_readbacks():
    """Validate identity and phase before admitting any source-derived stimulus."""
    from pywellen import Waveform

    reads = (Read(12, 8256, ACQUIRE_BLOCK_REQ_SOURCE_3), Read(12, 8257, ACQUIRE_BLOCK_REQ_SOURCE_3))
    for group, expected_hash in _WAVE_HASHES.items():
        path = _SOURCE_DIR / group / "parent.fst"
        assert sha256(path.read_bytes()).hexdigest() == expected_hash, path
        waveform = Waveform(str(path))
        signals = {var.full_name[len(_SLICE):]: var for var in waveform.all_vars()
                   if var.full_name.startswith(_SLICE)}
        rising = tuple(time for time, value in signals["clock"].signal if time > 0 and value == 1)
        assert rising == tuple(range(1, 2 * 1535, 2)), group

        for edge, read in zip((1141, 1158), reads, strict=True):
            expected = (1, 1, read.set_index, read.tag, 255, *read.replacer_info, 0, 0)
            for interface in ("reqArb.io_dirRead_s1_", "directory.io_read_"):
                sampled = []
                for field in _READ_FIELDS:
                    times, values = tuple(zip(*signals[interface + field].signal))
                    index = bisect_left(times, rising[edge]) - 1
                    assert index >= 0, (group, edge, interface, field)
                    sampled.append(int(values[index]))
                assert tuple(sampled) == expected, (group, edge, interface, sampled, expected)
    print("Both paired parent captures match the ordinary AcquireBlock readbacks at edges 1141 and 1158")
    return reads
