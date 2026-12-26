from .transactions import Access, Response


def check_response(access: Access, expected: Response, observed: Response):
    for field, wanted in vars(expected).items():
        actual = getattr(observed, field)
        assert actual == wanted, f"{access}: {field} expected {wanted}, observed {actual}"
