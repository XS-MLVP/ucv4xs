from .model import expected_outputs
from .transactions import Transfer


def check_transfer(transfer: Transfer, outputs: dict[str, int]):
    expected = expected_outputs(transfer)
    assert outputs.keys() == expected.keys(), f"unexpected fields: {outputs.keys() ^ expected.keys()}"
    for name, value in expected.items():
        changed = value ^ outputs[name]
        assert not changed, f"{name}: expected {value:#x}, got {outputs[name]:#x}, xor={changed:#x}"
