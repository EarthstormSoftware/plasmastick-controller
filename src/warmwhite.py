"""An RGBW strip (its white often a warm one), taking the red, green and blue everything else draws with: as much of each colour's light
as the white LED can give goes to it, and red, green and blue give only the rest.

The driver gamma-corrects all four channels alike (GAMMA), so the share of white is worked out from the values as they
are, and what's left of a channel is taken in linear light, through the two tables. Whole numbers only: drawing
allocates nothing, as the animations need.

Loaded only for such a strip: it and its tables take about 2.7 KB of heap.
"""
from array import array

GAMMA = 2.2


class WarmWhite:
    def __init__(self, strip, white):
        """strip: the plasma driver's, four channels. white: the (r, g, b) that looks like its white LED."""
        self.strip = strip
        self.white = white
        # A channel's value to its light (0-65535), and back in steps of 64
        self.linear = array('H', (int((v / 255) ** GAMMA * 65535 + 0.5) for v in range(256)))
        self.value = bytearray(int(((i * 64 + 32) / 65535) ** (1 / GAMMA) * 255 + 0.5) for i in range(1024))
        self.value[0] = 0

    def start(self):
        self.strip.start()

    def clear(self):
        self.strip.clear()

    def set_rgb(self, i, r, g, b):
        wr, wg, wb = self.white
        # The most white that gives no channel more than it was asked for
        w = 255
        if wr and r * 255 < w * wr:
            w = r * 255 // wr
        if wg and g * 255 < w * wg:
            w = g * 255 // wg
        if wb and b * 255 < w * wb:
            w = b * 255 // wb
        if w:
            linear, value = self.linear, self.value
            r = value[(linear[r] - linear[w * wr // 255]) >> 6]
            g = value[(linear[g] - linear[w * wg // 255]) >> 6]
            b = value[(linear[b] - linear[w * wb // 255]) >> 6]
        self.strip.set_rgb(i, r, g, b, w)
