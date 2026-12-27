def compare(check, key, pending, valid, data):
    check(f"M-{key}-VALID", expected=int(bool(pending)), actual=valid)
    if pending:
        check(f"M-{key}-DATA", expected=pending[0], actual=data)
