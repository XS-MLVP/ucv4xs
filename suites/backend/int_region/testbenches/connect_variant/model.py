class Slot:
    def __init__(self):
        self.queue = []
        self.cycle = 0

    @property
    def head(self):
        return self.queue[0][1] if self.queue else None

    def advance(self, request):
        self.cycle += 1
        if request.reset or request.flush:
            self.queue.clear()
            return
        if request.pop:
            assert self.queue, "empty consumption"
            self.queue.pop()
        if request.word is not None:
            assert not self.queue, "unlicensed overwrite"
            self.queue.append((self.cycle, request.word))
