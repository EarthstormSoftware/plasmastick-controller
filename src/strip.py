"""The Plasma Stick's LED strip, as an App Base light's output that draws itself (see base.light's _run_direct):
paint() sets every LED to one colour at a level, clear() turns them off, and the effects (effects.py) draw straight
into .strip (on an RGB + warm white strip, through warmwhite.py). The plasma driver sends its buffer to the LEDs by itself, and gamma-corrects what it's given, so its input
is already perceptual; anything below MIN_VISIBLE comes out as 0.
"""
import plasma

MIN_VISIBLE = 22


class Strip:
    def __init__(self, count, led_type, white=None):
        """led_type: 'RGB', 'RGBW' (its white left off) or 'RGBWW' (a warm white, which looks like white, (r, g, b))."""
        self.count = count
        rgbw = led_type != 'RGB'
        self.strip = plasma.WS2812(count, rgbw=rgbw, color_order=plasma.COLOR_ORDER_GRB if rgbw else
                                   plasma.COLOR_ORDER_RGB)
        if led_type == 'RGBWW':
            from warmwhite import WarmWhite
            self.strip = WarmWhite(self.strip, white)
        self.strip.start()

    def paint(self, colour, level):
        """colour (r, g, b, 0-255, perhaps mid-fade) at level (the share, 0-1, of full output) on every LED."""
        r, g, b = (int(c * level + 0.5) for c in colour)
        for i in range(self.count):
            self.strip.set_rgb(i, r, g, b)

    def clear(self):
        self.strip.clear()
