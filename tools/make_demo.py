"""
Render the demo animation and screenshot from the real driver reading the
simulated sensor. Needs Pillow and ffmpeg:  python -m tools.make_demo
"""
import pathlib
import subprocess

from PIL import Image, ImageDraw, ImageFont

from lib.FX29Sensor import FX29Sensor
from lib.simulator import SimulatedBus

W, H, S, FPS, SECONDS = 1280, 720, 2, 20, 12   # S = supersampling factor
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "images"

BG, PANEL, LINE = (13, 17, 23), (22, 27, 34), (48, 54, 61)
TEXT, MUTED = (230, 237, 243), (139, 148, 158)
ACCENT, WARN = (88, 166, 255), (227, 179, 65)
METAL, METAL_DARK, METAL_LIGHT = (150, 160, 172), (92, 102, 115), (196, 204, 214)


def font(size, style="Regular", mono=False):
    path = (f"/usr/share/fonts/truetype/dejavu/DejaVuSansMono{'-Bold' if style == 'Bold' else ''}.ttf"
            if mono else f"/usr/share/fonts/opentype/inter/Inter-{style}.otf")
    return ImageFont.truetype(path, size * S)


F_TITLE, F_SUB = font(30, "Bold"), font(17)
F_LABEL, F_BADGE = font(14, "SemiBold"), font(15, "Bold")
F_BIG, F_UNIT = font(64, "Bold", True), font(26, "SemiBold")
F_MONO, F_TICK = font(17, mono=True), font(13)


def xy(*values):
    return [v * S for v in values]


class Canvas:
    def __init__(self, image):
        self.d = ImageDraw.Draw(image)

    def box(self, rect, fill=None, outline=None, r=12, width=1):
        self.d.rounded_rectangle(xy(*rect), r * S, fill=fill, outline=outline, width=width * S)

    def text(self, x, y, s, f, fill=TEXT, anchor="la"):
        self.d.text(xy(x, y), s, font=f, fill=fill, anchor=anchor)

    def line(self, points, fill, width=1):
        self.d.line([(x * S, y * S) for x, y in points], fill=fill, width=width * S, joint="curve")

    def ellipse(self, rect, fill, outline=None, width=1):
        self.d.ellipse(xy(*rect), fill=fill, outline=outline, width=width * S)

    def polygon(self, points, fill):
        self.d.polygon([(x * S, y * S) for x, y in points], fill=fill)


PLOT = (540, 150, 1210, 620)      # plot area
F_MAX = 160.0


def px(t):
    return PLOT[0] + (PLOT[2] - PLOT[0]) * t / SECONDS


def py(force):
    return PLOT[3] - (PLOT[3] - PLOT[1]) * max(force, 0) / F_MAX


def background():
    image = Image.new("RGB", (W * S, H * S), BG)
    c = Canvas(image)
    c.text(40, 28, "FX29 force sensor over I²C", F_TITLE)
    c.text(40, 70, "The Python driver reading a software model of the sensor", F_SUB, MUTED)
    c.box((968, 34, 1240, 72), outline=WARN, r=19, width=2)
    c.text(1104, 53, "SIMULATED · NO HARDWARE", F_BADGE, WARN, "mm")
    c.box((40, 112, 440, 692), PANEL, LINE)
    c.box((470, 112, 1240, 692), PANEL, LINE)
    c.text(490, 126, "FORCE (N)", F_LABEL, MUTED)
    for force in range(0, 161, 40):
        c.line([(PLOT[0], py(force)), (PLOT[2], py(force))], LINE)
        c.text(PLOT[0] - 10, py(force), str(force), F_TICK, MUTED, "rm")
    for t in range(0, SECONDS + 1, 2):
        c.text(px(t), PLOT[3] + 16, f"{t} s", F_TICK, MUTED, "mm")
    c.text(875, 668, "Time", F_LABEL, MUTED, "mm")
    c.text(60, 560, "LAST I²C READ", F_LABEL, MUTED)
    return image


def draw_load_cell(c, force):
    """Schematic, not to scale: a puck with a centre button and a press above it."""
    cx, press = 240, 5 * min(force / 140, 1)
    c.ellipse((cx - 130, 334, cx + 130, 390), METAL_DARK)
    c.polygon([(cx - 130, 312), (cx + 130, 312), (cx + 130, 362), (cx - 130, 362)], METAL_DARK)
    c.ellipse((cx - 130, 284, cx + 130, 340), METAL, METAL_LIGHT, 2)
    c.ellipse((cx - 78, 295, cx + 78, 329), METAL_DARK)
    top = 282 + press
    c.polygon([(cx - 36, top), (cx + 36, top), (cx + 36, 312), (cx - 36, 312)], METAL)
    c.ellipse((cx - 36, 302, cx + 36, 322), METAL)
    c.ellipse((cx - 36, top - 10, cx + 36, top + 10), METAL_LIGHT)
    tip = top - 14 - 30 * (1 - min(force / 20, 1))       # arrow lands when loaded
    colour = ACCENT if force > 1 else LINE
    length = 36 + 54 * min(force / 140, 1)
    c.line([(cx, tip - length), (cx, tip - 16)], colour, 14)
    c.polygon([(cx - 22, tip - 20), (cx + 22, tip - 20), (cx, tip + 4)], colour)


def frames():
    now = [0.0]
    bus = SimulatedBus(clock=lambda: now[0])
    sensor = FX29Sensor(**bus.hardware())
    sensor.zero_offset, sensor.sensitivity = bus.nominal_calibration()

    seen = []
    read = bus.read_i2c_block_data

    def spy(*args):
        seen[:] = read(*args)
        return list(seen)

    bus.read_i2c_block_data = spy

    base = background()
    history = []
    for n in range(FPS * SECONDS):
        now[0] = 0.01 + n / FPS        # after the sensor's start-up time
        force = sensor.read_force()
        history.append((px(n / FPS), py(force)))

        image = base.copy()
        c = Canvas(image)
        draw_load_cell(c, force)
        shown = 0.0 if abs(force) < 0.05 else force
        c.text(300, 468, f"{shown:.1f}", F_BIG, TEXT, "rs")
        c.text(312, 468, "N", F_UNIT, MUTED, "ls")
        c.box((60, 500, 420, 510), LINE, r=5)
        if force > 1:
            c.box((60, 500, 60 + 360 * min(force / F_MAX, 1), 510), ACCENT, r=5)
        count = ((seen[0] << 8) | seen[1]) & 0x3FFF
        for i, (key, value) in enumerate((("bytes", f"0x{seen[0]:02X} 0x{seen[1]:02X}"),
                                          ("count", f"{count} / 16383"),
                                          ("status", ("normal", "command", "stale", "fault")[sensor.status]))):
            c.text(60, 588 + 30 * i, key, F_MONO, MUTED)
            c.text(420, 588 + 30 * i, value, F_MONO, TEXT, "ra")
        if len(history) > 1:
            c.line(history, ACCENT, 3)
        x, y = history[-1]
        c.ellipse((x - 6, y - 6, x + 6, y + 6), ACCENT, TEXT, 2)
        yield image.resize((W, H), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    video = OUT / "demo.mp4"
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(video)],
        stdin=subprocess.PIPE)
    for n, frame in enumerate(frames()):
        encoder.stdin.write(frame.tobytes())
        if n == int(FPS * 6.2):               # mid-way through the second press
            frame.save(OUT / "demo.png")
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf",
         "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];"
         "[b][p]paletteuse=dither=none", str(OUT / "demo.gif")], check=True)


if __name__ == "__main__":
    main()
