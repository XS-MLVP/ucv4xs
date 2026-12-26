
class DCacheEccCorrectModel:
    def __init__(self):
        self.tag_regs = [0] * 4
        self.tag_mask_regs = [0] * 4

    def reset(self):
        self.tag_regs = [0] * 4
        self.tag_mask_regs = [0] * 4

    def capture(self, tags, tag_masks):
        self.tag_regs = list(tags)
        self.tag_mask_regs = list(tag_masks)

    def expected_tags(self):
        return [
            self.tag_regs[i] ^ self.tag_mask_regs[i]
            for i in range(4)
        ]

    @staticmethod
    def expected_data(data, data_masks):
        return [data[i] ^ data_masks[i] for i in range(32)]
