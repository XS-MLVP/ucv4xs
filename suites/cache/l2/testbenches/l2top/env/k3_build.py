"""Check both the replay origin and the generated library in use."""

import hashlib
import json
from pathlib import Path
from functools import lru_cache
from suites.cache.l2 import ROOT


@lru_cache(maxsize=1)
def check_k3_library(library, origin):
    assert origin == '0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49', 'unexpected replay source'
    package = (ROOT / 'dut/l2top').resolve()
    assert library.resolve() == package / 'libUTL2TopDut.so'
    receipt = json.loads((package.parent / 'build.json').read_text())
    assert receipt['dut'] == 'l2top' and receipt['top'] == 'L2Top'
    assert receipt['smoke'] == 'PASS'
    closure = json.loads((ROOT / 'rtl/l2top/source.json').read_text())
    assert receipt['baseline']['commit'] == closure['baseline']['commit']
    with library.open('rb') as binary:
        assert receipt['outputs'][library.name] == hashlib.file_digest(binary, 'sha256').hexdigest()
