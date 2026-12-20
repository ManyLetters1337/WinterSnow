"""Generates icon.ico (snowflake on a dark-blue disc) for the .exe."""
import math
from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.ellipse([8, 8, S - 8, S - 8], fill=(30, 60, 120, 255))
c, r = S / 2, 88
for a in range(3):
    ang = a * math.pi / 3
    dx, dy = r * math.cos(ang), r * math.sin(ang)
    d.line([c - dx, c - dy, c + dx, c + dy], fill="white", width=14)
    for s in (-1, 1):                                  # little branches
        bx, by = c + s * dx * 0.6, c + s * dy * 0.6
        for k in (-1, 1):
            ba = ang + k * math.pi / 4
            d.line([bx, by, bx + s * 30 * math.cos(ba), by + s * 30 * math.sin(ba)], fill="white", width=9)
img.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon.ico written")
