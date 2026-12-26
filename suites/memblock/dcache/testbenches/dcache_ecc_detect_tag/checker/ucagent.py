"""Field comparisons for DCacheEccDetect_160 responses."""

from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.model.ucagent import EccResult


def check_flags(ut_check, matrix_id, expected, actual):
    """Compare both output flags against the independent expected result."""
    if not isinstance(expected, EccResult):
        raise TypeError("expected must be an EccResult")
    ut_check(
        matrix_id,
        expected=expected.flags(),
        actual=(
            actual["io_correctable"],
            actual["io_uncorrectable"],
        ),
    )


def check_mask(ut_check, matrix_id, expected, actual):
    """Compare the complete 36-bit error mask against independent expected."""
    if not isinstance(expected, EccResult):
        raise TypeError("expected must be an EccResult")
    ut_check(
        matrix_id,
        expected=expected.mask(),
        actual=actual["io_errorMask"],
    )
