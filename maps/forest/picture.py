#!/usr/bin/env python3
"""Draw the forest course without the game: an overview with labels, or a view from any spot.

    python3 maps/forest/picture.py overview.png [--paths paths.json]          from above; paths come from tests/test_course.py --paths
    python3 maps/forest/picture.py view.png --eye 0 6 4 --at 0 12 -40          as a camera would see it (plain light, no shadows)

Run maps/forest/make.py first. Needs numpy and pillow. Points are strewn over the triangles, the nearest wins: rough, but quick."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

MADE = Path(__file__).resolve().parent / "made"
LIGHT = np.array([0.45, 0.8, 0.4]) / np.linalg.norm([0.45, 0.8, 0.4])
LABELS = [("START and way out", (0, 0, 3), (-34, 44)), ("1  SPROUT GROVE\nwarm-up, green oaks", (0, 12, -42), (-150, -10)), ("2  REDWOOD RUN\nlong straight, 3 webs", (0, 12, -121), (-160, -20)),
          ("3  THE ELBOW\nround the violet trunk", (28, 30, -170), (-60, -80)), ("4  GOLDCROWN\ngaps grow, hops, beam", (100, 12, -162), (-30, -110)),
          ("NEEDLE'S EYE\nthrough the ring", (151, 16, -157), (-40, -120)), ("5  ROOTGATE\nswing under the roots", (170, 14, -126), (60, -40)), ("6  SLATE WALL\nledge on a plain cliff", (187, 16, -58), (40, 30)),
          ("7  KING'S CLEARING\none giant tree", (95, 50, -78), (60, -90)), ("FINISH nest, 31 m up", (87, 32, -78), (-190, -60)), ("THE LONG DROP\nlanding circle", (40, 1, -66), (-120, 60)), ("LANDING HILL\n20 degree slope", (40, 6, -100), (-130, -10))]


def load(name):
    """-> {material: (triangles, 3, 3)}"""
    v, f, out, mat = [], [], {}, None
    for line in (MADE / name).read_text().splitlines():
        if line.startswith("v "):
            v.append([float(x) for x in line.split()[1:]])
        elif line.startswith("usemtl"):
            mat = out.setdefault(line.split()[1], [])
        elif line.startswith("f "):
            mat.append([int(x.split("/")[0]) - 1 for x in line.split()[1:]])
    v = np.array(v)
    return {m: v[np.array(t)] for m, t in out.items()}


def draw(parts, project, size, near=None, leaves=1.0):
    """Every triangle facing the camera, as points. project: (n, 3) -> x, y in pixels and depth (small = near)."""
    rng = np.random.default_rng(1)
    w, h = size
    at, depth, colour = [], [], []
    for name, p in parts.items():
        base = np.asarray(Image.open(MADE / f"{name}_albedo.png").convert("RGB").resize((64, 64), Image.BOX), float).reshape(-1, 3)
        q = project(p.reshape(-1, 3)).reshape(-1, 3, 3)
        u, v = q[:, 1, :2] - q[:, 0, :2], q[:, 2, :2] - q[:, 0, :2]
        area = u[:, 1] * v[:, 0] - u[:, 0] * v[:, 1]                            # above 0: seen from its front
        keep = (area > 0) & (q[..., 2].min(1) > 0.2) & (q[..., 0].max(1) > 0) & (q[..., 0].min(1) < w) & (q[..., 1].max(1) > 0) & (q[..., 1].min(1) < h)
        p, q, area = p[keep], q[keep], area[keep]
        if not len(p):
            continue
        g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        shade = 0.5 + 0.6 * np.clip(g @ LIGHT / np.linalg.norm(g, axis=1), 0, 1)
        n = np.minimum(np.ceil(area * 1.6 + 1), 400_000).astype(int)
        k = np.repeat(np.arange(len(p)), n)
        a, b = rng.random(len(k)), rng.random(len(k))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        s = q[k, 0] + (q[k, 1] - q[k, 0]) * a[:, None] + (q[k, 2] - q[k, 0]) * b[:, None]
        on = (s[:, 0] >= 0) & (s[:, 0] < w) & (s[:, 1] >= 0) & (s[:, 1] < h)
        if name.startswith("leaf") and leaves < 1:                              # a fixed pattern of holes, to see the way below
            on &= ((s[:, 0].astype(int) * 7 + s[:, 1].astype(int) * 13) % 20) < leaves * 20
        s, k = s[on], k[on]
        at.append(s[:, 1].astype(int) * w + s[:, 0].astype(int))
        depth.append(s[:, 2])
        colour.append(np.clip(base[(k * 131) % len(base)] * 0.45 + base.mean(0) * 0.55, 0, 255) * shade[k][:, None] * 1.25)
    at, depth, colour = np.concatenate(at), np.concatenate(depth), np.concatenate(colour)
    order = np.argsort(-depth, kind="stable")
    img = np.full((w * h, 3), (178, 206, 226), float)
    img[at[order]] = colour[order]
    return Image.fromarray(np.clip(img, 0, 255).astype("u1").reshape(h, w, 3))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("png")
    ap.add_argument("--paths", type=Path)
    ap.add_argument("--eye", type=float, nargs=3)
    ap.add_argument("--at", type=float, nargs=3)
    a = ap.parse_args()
    if (a.eye is None) != (a.at is None):
        ap.error("--eye and --at go together")
    solid, looks = load("solid.obj"), load("looks.obj")
    parts = {m: np.concatenate([x[m] for x in (solid, looks) if m in x]) for m in {**solid, **looks}}
    if a.eye:
        f = np.subtract(a.at, a.eye) / np.linalg.norm(np.subtract(a.at, a.eye))
        r = np.cross(f, [0, 1, 0]) / np.linalg.norm(np.cross(f, [0, 1, 0]))
        frame = np.array([r, np.cross(r, f), f])

        def see(p):
            q = (p - a.eye) @ frame.T
            z = np.maximum(q[:, 2], 0.05)
            return np.stack([800 + q[:, 0] / z * 800, 450 - q[:, 1] / z * 800, np.where(q[:, 2] > 0.2, q[:, 2], 0)], -1)
        draw(parts, see, (1600, 900)).save(a.png)
        return
    course = json.loads((MADE / "course.json").read_text())
    tilt, scale, w, h = np.radians(52), 7.6, 1960, 1560
    down = np.array([0, -np.sin(tilt), -np.cos(tilt)])
    up = np.array([0, np.cos(tilt), -np.sin(tilt)])

    def see(p):
        p = np.asarray(p, float)
        q = p - [81, 8, -92]
        return np.stack([w / 2 + q[:, 0] * scale, h / 2 + 40 - (q @ up) * scale, 400 + q @ down], -1)
    img = draw(parts, see, (w, h), leaves=0.4)
    d = ImageDraw.Draw(img)
    paths = json.loads(a.paths.read_text()) if a.paths else {}
    for path in paths.values():
        d.line([tuple(q[:2]) for q in see(path)], fill=(255, 255, 255), width=5)
        d.line([tuple(q[:2]) for q in see(path)], fill=(220, 30, 60), width=2)
    for k in course["knots"].values():
        (x, y, _), = see([k])
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(255, 140, 20), outline=(60, 20, 0), width=2)
    small = ImageFont.load_default(15)
    for name, p in course["platforms"].items():
        (x, y, _), = see([p[:3]])
        d.text((x, y), name, fill="white", font=small, anchor="mm", stroke_width=3, stroke_fill="black")
    font = ImageFont.load_default(21)
    for text, spot, (dx, dy) in LABELS:
        (x, y, _), = see([spot])
        d.line([x, y, x + dx, y + dy], fill="white", width=2)
        box = d.multiline_textbbox((x + dx, y + dy), text, font=font, anchor="mm", align="center")
        d.rounded_rectangle([box[0] - 8, box[1] - 6, box[2] + 8, box[3] + 6], 6, fill=(20, 26, 34), outline="white")
        d.multiline_text((x + dx, y + dy), text, fill="white", font=font, anchor="mm", align="center")
    d.text((14, h - 34), "Orange: the knots to shoot at. Red: a way flown by the test (child Link). Leaves are drawn half see-through. Not a picture from the game.", fill="black", font=small)
    img.save(a.png)


if __name__ == "__main__":
    main()
