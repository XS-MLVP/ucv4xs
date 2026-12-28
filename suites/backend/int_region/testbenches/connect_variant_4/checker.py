"""Compare each post-edge snapshot before allowing another drive."""


def compare(check, event, expected, valid, data, tail=False):
    index = int(tail and event in ("RESET", "POP", "FLUSH"))
    check(f"M-{event}-{index}", expected=int(bool(expected)), actual=valid)
    if expected:
        check(f"M-{event}-1", expected=expected, actual=data)
