# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests cursor region and image mapping. It uses synthetic frames.
# -------------------------
from io import BytesIO
from PIL import Image
import pytest
from src.visual_focus import focused_capture, focus_region, normalized_region


def test_cursor_is_mapped_across_dpi_scaling():
    rect = focus_region((200, 100), (1000, 500), (2000, 1000),
                        crop_width=400, crop_height=200)
    assert rect == (200, 100, 600, 300)
    assert normalized_region(rect, (2000, 1000)) == [100, 100, 300, 300]


def test_cursor_clamps_to_edges():
    rect = focus_region((1, 1), (1000, 500), (2000, 1000))
    assert rect == (0, 0, 640, 400)
    with pytest.raises(ValueError):
        focus_region((-1, 30), (1000, 500), (2000, 1000))


def test_focused_capture_matches_highlight():
    out = BytesIO()
    Image.new("RGB", (1200, 800), "white").save(out, format="PNG")
    crop, region = focused_capture(out.getvalue(), (600, 400), (1200, 800))
    with Image.open(BytesIO(crop)) as image:
        assert image.size == (640, 400)
    assert region == [233, 250, 767, 750]
