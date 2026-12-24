"""Temporary toffee source dump (removed after use)."""

import os


def test_dump_toffee():
    import toffee

    root = os.path.dirname(toffee.__file__)
    parts = []
    for name in sorted(os.listdir(root)):
        parts.append("### ENTRY " + name)
        full = os.path.join(root, name)
        if os.path.isfile(full) and name.endswith(".py"):
            with open(full, "r", encoding="utf-8") as handle:
                parts.append(handle.read())
        elif os.path.isdir(full):
            for sub in sorted(os.listdir(full)):
                if sub.endswith(".py"):
                    parts.append("### FILE " + name + "/" + sub)
                    with open(os.path.join(full, sub), "r", encoding="utf-8") as handle:
                        parts.append(handle.read())
    with open("_api_probe.txt", "w", encoding="utf-8") as out:
        out.write("\n".join(parts))
    assert True
