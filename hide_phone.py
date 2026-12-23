"""Covers phone numbers and e-mail addresses that a seller has written inside a picture.

Reads the picture with Tesseract at several sizes, paints over what it finds, and reads it again.
"""
from __future__ import annotations

import csv
import io
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageChops, ImageDraw, ImageOps

DIGITS = 7  # a phone number has 10, but one or two may be misread; prices and weights are shorter
# How the picture is read: which colours, the longest side in pixels, and Tesseract's layout setting.
# Each one alone misses some numbers; coloured letters with an outline need "darkest" or "white".
READINGS = [("grey", 1000, 6), ("grey", 1300, 11), ("grey", 1600, 6), ("grey", 2200, 12),
            ("darkest", 1000, 11), ("darkest", 1000, 12), ("darkest", 1600, 11), ("darkest", 2200, 12),
            ("white", 1000, 11), ("white", 1600, 12), ("lightest", 1000, 6), ("lightest", 2200, 11)]
LOOKALIKE = str.maketrans("OoQDlI|SsB", "0000111558")


def one_colour(im: Image.Image, how: str) -> Image.Image:
    if how == "grey":
        return im.convert("L")
    r, g, b = im.split()
    if how == "lightest":
        return ImageChops.lighter(ImageChops.lighter(r, g), b)
    dark = ImageChops.darker(ImageChops.darker(r, g), b)
    return dark if how == "darkest" else dark.point(lambda v: 0 if v > 215 else 255)


def words(im: Image.Image, how: str, side: int, layout: int) -> list[tuple[str, int, int, int, int]]:
    """Each word read, with its box in the picture's own pixels."""
    scale = side / max(im.size)
    g = ImageOps.autocontrast(one_colour(im, how).resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS))
    data = io.BytesIO()
    g.save(data, "PNG")
    r = subprocess.run(["tesseract", "-", "-", "-l", "eng", "--psm", str(layout), "tsv"], input=data.getvalue(),
                       capture_output=True, timeout=90, check=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    found = []
    for x in csv.DictReader(io.StringIO(r.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if (x["text"] or "").strip():
            found.append((x["text"].strip(), *(round(int(x[k]) / scale) for k in ("left", "top", "width", "height"))))
    return found


def private(found: list[tuple[str, int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    """Boxes (left, top, right, bottom) of phone numbers and e-mail addresses among the words."""
    boxes, parts = [], []
    for text, x, y, w, h in found:
        if re.search(r"\w@\w|@\w+\.|gmail|\.com\b", text, re.I):
            boxes.append((x, y, x + w, y + h))
            continue
        n = sum(c.isdigit() for c in text.translate(LOOKALIKE))
        if any(c.isdigit() for c in text) and n >= 0.6 * len(re.sub(r"[\s+\-().,:/]", "", text)):
            parts.append((x, y, x + w, y + h, n))
    parts.sort()
    while parts:  # join pieces standing next to each other on a line: 98765 43210
        a = parts.pop(0)
        x0, y0, x1, y1, n = a
        for b in list(parts):
            h = min(y1 - y0, b[3] - b[1])
            if min(y1, b[3]) - max(y0, b[1]) > 0.5 * h and b[0] - x1 < 1.5 * max(y1 - y0, b[3] - b[1]):
                x0, y0, x1, y1, n = x0, min(y0, b[1]), max(x1, b[2]), max(y1, b[3]), n + b[4]
                parts.remove(b)
        if n >= DIGITS:
            boxes.append((x0, y0, x1, y1))
    return boxes


def look(im: Image.Image) -> list[tuple[int, int, int, int]]:
    with ThreadPoolExecutor(4) as pool:
        return [box for found in pool.map(lambda r: private(words(im, *r)), READINGS) for box in found]


def hide(im: Image.Image) -> tuple[Image.Image, int]:
    """The picture with numbers covered, and how many places were covered. Raises OSError if some can't be."""
    im, count = im.convert("RGB"), 0
    for _ in range(4):
        boxes = look(im)
        if not boxes:
            return im, count
        count += len(boxes)
        d = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in boxes:
            h = y1 - y0
            # Wider than what was read: the first or last digit may have been missed.
            box = (max(0, x0 - h), max(0, y0 - h // 4), min(im.width - 1, x1 + h), min(im.height - 1, y1 + h // 4))
            d.rounded_rectangle(box, radius=h // 3, fill=(28, 90, 42))
    raise OSError("a phone number could not be covered")
