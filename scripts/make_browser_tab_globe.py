#!/usr/bin/env python3
"""Build the monochrome tab animation. Telegram supplies both glass tints at runtime."""
import gzip
import json
from math import atan2, cos, exp, pi, sin, sqrt
from pathlib import Path

LAST = 50
RADIUS = 117  # 21.9 pt diameter in the tab's 48 pt canvas


def smooth(x, start, end):
    u = min(1, max(0, (x - start) / (end - start)))
    return u * u * (3 - 2 * u)


def frame_geometry(index):
    # The start and end poses must be identical down to rounding and strand order.
    u = 0 if index == LAST else index / LAST
    t = smooth(u, .055, .92)
    pulse = sin(pi * u) ** 2
    radius = RADIUS * (1 - .093 * exp(-(u - .086) ** 2 / .003) * smooth(u, 0, .065)
                       + .13 * exp(-(u - .298) ** 2 / .019) - .038 * exp(-(u - .78) ** 2 / .007))
    yaw = pi * (.5 * t + .035 * sin(pi * t) ** 2 - .013 * sin(2 * pi * u))
    tilt = -.34 * pulse
    roll = -.35 * sin(pi * t) + .055 * sin(2 * pi * t)

    def xy(x, y, angle):
        return [round(radius * (x * cos(angle) - y * sin(angle))),
                round(radius * (y * cos(angle) + x * sin(angle)))]

    def project(lon, lat):
        x, y, z = sin(lon) * cos(lat), sin(lat), cos(lon) * cos(lat)
        y, z = y * cos(tilt) - z * sin(tilt), z * cos(tilt) + y * sin(tilt)
        return xy(x * (1 - .48 * z), y * (1 - .32 * z), roll)

    # Clip each meridian and parallel at the visible hemisphere. The far pole
    # rolls out of sight during the turn, so the grid never doubles back.
    strands = []
    for i in range(8):
        lon = yaw + i * pi / 4
        stop = atan2(cos(lon) * cos(tilt), -sin(tilt))
        strands.append([project(lon, -pi / 2 + (stop + pi / 2) * j / 8) for j in range(9)])
    for lat in (-.802, 0, .802):
        edge = atan2(sqrt(cos(tilt) ** 2 - sin(lat) ** 2), -sin(lat) * sin(tilt))
        strands.append([project(edge * (j / 4 - 1), lat) for j in range(9)])

    angle = pi * (1.15 - 1.865 * smooth(u, .10, .90))
    opacity = smooth(u, .08, .23) * (1 - smooth(u, .72, .95))

    def orbit(delta):
        a = angle + delta
        x, y = 1.32 * cos(a), .48 * sin(a)
        visible = y >= 0 or x * x + y * y > 1
        return xy(x, y, -.43), round(100 * opacity * visible)

    return strands, round(radius * 2), round(100 - 32 * pulse), orbit


def prop(value):
    return {'a': 0, 'k': value}


def track(values):
    # Every sample is a complete frame. No interpolation across an occlusion.
    return {'a': 1, 'k': [{'t': i, 'h': 1, 's': v if isinstance(v, list) else [v]}
                          for i, v in enumerate(values)]}


def spline(vertices):
    incoming = []
    outgoing = []
    for i, p in enumerate(vertices):
        a = vertices[i - 1] if i else p
        b = vertices[i + 1] if i + 1 < len(vertices) else p
        tangent = [round((b[k] - a[k]) / 6) for k in (0, 1)]
        incoming.append([-v for v in tangent])
        outgoing.append(tangent)
    return {'i': incoming, 'o': outgoing, 'v': vertices, 'c': False}


def animation():
    grid, diameter, intensity, orbit = zip(*(frame_geometry(i) for i in range(LAST + 1)))
    layers = []

    def layer(name, shapes, opacity):
        layers.append({'ty': 4, 'nm': name, 'ind': len(layers) + 1, 'ip': 0, 'op': LAST + 1,
                       'st': 0, 'sr': 1, 'ddd': 0, 'ks': {'p': prop([256, 256, 0]),
                       'a': prop([0, 0, 0]), 's': prop([100, 100, 100]), 'r': prop(0),
                       'o': track(opacity)}, 'shapes': shapes})

    def disk(size, pos):
        return {'ty': 'el', 'd': 1, 'p': pos, 's': size}

    def stroke(width):
        return {'ty': 'st', 'o': prop(100), 'c': prop([1, 1, 1, 1]),
                'w': prop(width), 'lc': 2, 'lj': 2}

    def path(samples):
        return {'ty': 'sh', 'ks': track([spline(points) for points in samples])}

    # Keep the satellite luminous even though iOS tints the whole glyph as a template.
    center, alpha = zip(*(f(0) for f in orbit))
    for size, strength in [(39, 1), (58, .25), (82, .09)]:
        layer('Light', [disk(prop([size, size]), track(center)),
                        {'ty': 'fl', 'o': prop(100), 'c': prop([1, 1, 1, 1]), 'r': 1}],
              [round(a * strength) for a in alpha])
    for i in range(6):
        samples = [[f(.20 * i + .05 * j)[0] for j in range(5)] for f in orbit]
        layer('Trail', [path(samples), stroke(17 - 2 * i)],
              [round(f(.20 * i + .1)[1] * (1 - i / 6)) for f in orbit])
    mesh = [path(samples) for samples in zip(*grid)]
    mesh.append(disk(track([[d, d] for d in diameter]), prop([0, 0])))
    layer('Globe', mesh + [stroke(16)], intensity)
    return {'v': '5.7.4', 'tgs': 1, 'fr': 60, 'ip': 0, 'op': LAST + 1, 'w': 512,
            'h': 512, 'ddd': 0, 'assets': [], 'layers': layers}


if __name__ == '__main__':
    data = json.dumps(animation(), separators=(',', ':')).encode()
    output = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5/NagramiXTabBrowser.tgs'
    output.write_bytes(gzip.compress(data, mtime=0))
