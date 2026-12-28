from toffee import Scoreboard


class Checker:
    def __init__(self, board: Scoreboard):
        self.board = board
        self.count = 0

    def compare(self, request, sample, expected):
        self.board.check(expected=(request.mask, request.index), actual=sample[:2])
        if expected is not None:
            self.board.check(expected=expected, actual=sample[2])
        else:
            assert request.mask.bit_count() != 1
        self.count += 1

    def finish(self, total):
        self.board.check(expected=total, actual=self.count)
