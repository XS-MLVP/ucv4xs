def check_entries(table: str, actual: list[dict], expected: list[dict], note: str = "") -> None:
    assert len(actual) == len(expected) == 32, f"{note}: expected 32 {table} entries"
    for index, (got, wanted) in enumerate(zip(actual, expected, strict=True)):
        assert got.keys() == wanted.keys(), f"{table}[{index}] field mismatch"
        for key, value in wanted.items():
            assert got[key] == value, f"{note} {table}[{index}].{key}: expected {value:#x}, got {got[key]:#x}"
