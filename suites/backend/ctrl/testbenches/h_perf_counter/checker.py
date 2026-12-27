from .model import predict


class Pending:
    def __init__(self):
        self.due = {}
        self.checked = 0

    def accept(self, edge, event):
        if edge + 3 in self.due or edge != self.checked + len(self.due) + 1:
            raise AssertionError(f"Unexpected acceptance edge {edge}")
        self.due[edge + 3] = (event, predict(event))

    def compare(self, edge, actual, check, matrix, coverage):
        event, expected = self.due.pop(edge)
        coverage.sample(event.word, actual, edge == 4)
        if matrix:
            check(matrix, expected=expected, actual=actual)
        assert expected == actual, (edge, event, expected, actual)
        self.checked += 1

    def finish(self, count):
        assert count == self.checked and not self.due, (self.checked, self.due)
