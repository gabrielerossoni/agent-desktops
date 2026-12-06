"""Premultiplied BGRA for the desktop perimeter and the banner's soft glow."""
import math
from itertools import chain


def render_glow(width, height, extent, banner=None, blur=16):
    if width <= 0 or height <= 0 or extent <= 0:
        raise ValueError('Glow dimensions must be positive')
    extent = min(extent, max(1, min(width, height) // 2))
    color = (0, 177, 255)
    pixels = [bytes((color[2] * alpha // 255, color[1] * alpha // 255, 0, alpha)) for alpha in range(256)]
    fade = [round(142 * (1 - distance / extent) ** 2.2) for distance in range(extent)] + [0]
    fade[0] = 185
    horizontal = [min(x, width - x - 1, extent) for x in range(width)]
    rows = {}
    data = bytearray()
    for y in range(height):
        distance = min(y, height - y - 1, extent)
        if distance not in rows:
            vertical = fade[distance]
            rows[distance] = b''.join(pixels[fade[x] + vertical * (255 - fade[x]) // 255] for x in horizontal)
        data.extend(rows[distance])
    if banner is not None:
        x, y, bar_width, bar_height, radius = banner
        center_x, center_y = x + bar_width / 2, y + bar_height / 2 + blur / 4
        pad = math.ceil(blur * 2.5)
        left,right=max(0,x-pad),min(width,x+bar_width+pad)
        core_left=max(left,math.ceil(x+radius),extent)
        core_right=min(right,math.floor(x+bar_width-radius),width-extent)
        if core_right<core_left:core_left=core_right=left
        for py in range(max(0, y - pad), min(height, y + bar_height + pad)):
            qy=abs(py-center_y)-(bar_height/2-radius)
            # The straight middle of the rounded banner has one alpha per row.
            # Fill it in bulk; preserve the exact corner/perimeter calculation.
            if core_right>core_left:
                alpha=round(100*math.exp(-max(0,qy-radius)**2/(2*blur**2)))
                start=(py*width+core_left)*4
                alpha+=data[start+3]*(255-alpha)//255
                data[start:(py*width+core_right)*4]=pixels[alpha]*(core_right-core_left)
            for px in chain(range(left,core_left),range(core_right,right)):
                qx = abs(px - center_x) - (bar_width / 2 - radius)
                distance = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - radius
                alpha = round(100 * math.exp(-max(0, distance) ** 2 / (2 * blur ** 2)))
                index = (py * width + px) * 4
                alpha += data[index + 3] * (255 - alpha) // 255
                data[index:index + 4] = pixels[alpha]
    return data
