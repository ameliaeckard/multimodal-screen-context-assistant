# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests cursor-grounded visual crop mapping. It checks synthetic logical and physical screen sizes.
# -------------------------
import pytest
from src.visual_focus import external_pointer, focus_region, normalized_region


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5])
def test_crop_scales_logical_pointer_to_physical_pixels(scale):
    size = (1600, 900)
    image = tuple(round(n*scale) for n in size)
    rect = focus_region((800, 450), size, image)
    left, top, right, bottom = rect
    assert right-left == 640 and bottom-top == 400
    assert abs((left+right)/2-800*scale) <= 1
    assert abs((top+bottom)/2-450*scale) <= 1
    assert all(0 <= n <= 1000 for n in normalized_region(rect, image))


@pytest.mark.parametrize("point", [(0, 0), (1599, 899)])
def test_edge_crops_remain_inside_image(point):
    l,t,r,b = focus_region(point, (1600, 900), (2000, 1125))
    assert 0 <= l < r <= 2000 and 0 <= t < b <= 1125
    assert r-l == 640 and b-t == 400


def test_pointer_on_iris_or_secondary_screen_is_not_grounded():
    boxes = ((50, 50, 300, 200), (500, 500, 600, 600))
    assert external_pointer((100, 100), (1000, 800), boxes) is None
    assert external_pointer((501, 501), (1000, 800), boxes) is None
    assert external_pointer((-1, 100), (1000, 800), boxes) is None
    assert external_pointer((1000, 100), (1000, 800), boxes) is None
    assert external_pointer((400, 400), (1000, 800), boxes) == (400, 400)
