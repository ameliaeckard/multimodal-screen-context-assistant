"""Ground a user-pointed question to the cursor and the captured screen.

Tk pointer coordinates may be logical pixels on a DPI-scaled Windows desktop,
while Pillow captures physical pixels. Convert using screen dimensions.
"""
from __future__ import annotations
from io import BytesIO
from PIL import Image


def focus_region(pointer: tuple[int, int], logical_size: tuple[int, int],
                 image_size: tuple[int, int], *, crop_width: int = 640,
                 crop_height: int = 400) -> tuple[int, int, int, int]:
    """Return screenshot-pixel rectangle centered near the pointed element."""
    sw, sh = logical_size
    iw, ih = image_size
    if min(sw, sh, iw, ih) <= 0:
        raise ValueError("Invalid display or image dimensions.")
    px, py = pointer
    if not (0 <= px < sw and 0 <= py < sh):
        raise ValueError("Cursor is not on the captured primary monitor.")
    x = round(px * iw / sw)
    y = round(py * ih / sh)
    w, h = min(crop_width, iw), min(crop_height, ih)
    left = max(0, min(x - w // 2, iw - w))
    top = max(0, min(y - h // 2, ih - h))
    return left, top, left + w, top + h


def normalized_region(rect: tuple[int, int, int, int],
                      image_size: tuple[int, int]) -> list[int]:
    iw, ih = image_size
    if iw <= 0 or ih <= 0:
        raise ValueError("Invalid screen dimensions.")
    l, t, r, b = rect
    return [round(l * 1000 / iw), round(t * 1000 / ih),
            round(r * 1000 / iw), round(b * 1000 / ih)]


def focused_capture(png: bytes, pointer: tuple[int, int],
                    logical_size: tuple[int, int]) -> tuple[bytes, list[int]]:
    """Return crop PNG and its matching overlay coordinates."""
    with Image.open(BytesIO(png)) as source:
        rect = focus_region(pointer, logical_size, source.size)
        cropped = source.crop(rect)
        buff = BytesIO()
        cropped.save(buff, format="PNG")
        return buff.getvalue(), normalized_region(rect, source.size)


def external_pointer(pointer: tuple[int, int], logical_size: tuple[int, int],
                     excluded_boxes=()) -> tuple[int, int] | None:
    """Only ground a question to the captured desktop, not Iris's own widgets."""
    x, y = pointer
    width, height = logical_size
    if not (0 <= x < width and 0 <= y < height):
        return None
    if any(left <= x < right and top <= y < bottom
           for left, top, right, bottom in excluded_boxes):
        return None
    return pointer
