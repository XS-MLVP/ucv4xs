class OutputMonitor:
    def __init__(self, port_bundle):
        self.port_bundle = port_bundle

    def sample(self):
        return self.port_bundle.sample_outputs()
