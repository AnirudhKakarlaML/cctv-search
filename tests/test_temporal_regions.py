from dataclasses import FrozenInstanceError

import pytest

from cctv_search.temporal import Camera, Region


def valid_camera(**overrides):
    values = {
        "camera_id": "cam-001",
        "name": "Main Hall Camera",
        "frame_width": 1920,
        "frame_height": 1080,
    }
    values.update(overrides)
    return Camera(**values)


def valid_region(**overrides):
    values = {
        "region_id": "door-main",
        "camera_id": "cam-001",
        "name": "Main Door",
        "region_type": "door",
        "polygon": [(0.7, 0.1), (0.95, 0.1), (0.95, 0.5), (0.7, 0.5)],
    }
    values.update(overrides)
    return Region(**values)


def test_creates_camera():
    camera = valid_camera()
    assert camera.camera_id == "cam-001"
    assert camera.frame_width == 1920
    assert camera.frame_height == 1080


@pytest.mark.parametrize(
    "field,value",
    [
        ("camera_id", ""),
        ("camera_id", "   "),
        ("name", ""),
        ("name", "   "),
        ("frame_width", 0),
        ("frame_height", -1),
        ("frame_width", True),
        ("frame_height", 1080.0),
    ],
)
def test_rejects_invalid_camera_fields(field, value):
    with pytest.raises(ValueError):
        valid_camera(**{field: value})


def test_creates_region_and_normalizes_polygon_to_immutable_tuples():
    region = valid_region(polygon=[(0, 0), (1, 0), (1, 1), (0, 1)])
    assert region.polygon == ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    with pytest.raises(FrozenInstanceError):
        region.name = "Changed"


@pytest.mark.parametrize(
    "field,value",
    [
        ("region_id", ""),
        ("camera_id", " "),
        ("name", ""),
        ("region_type", "window"),
        ("region_type", "Door"),
    ],
)
def test_rejects_invalid_region_fields(field, value):
    with pytest.raises(ValueError):
        valid_region(**{field: value})


@pytest.mark.parametrize(
    "polygon",
    [
        [],
        [(0.1, 0.1), (0.2, 0.2)],
        [(0, 0), (1, 0), (1, 1), (0, 0)],
        [(0, 0), (1, 1), (0, 1), (1, 0)],
        [(0, 0), (0.5, 0.5), (1, 1), (0, 1), (1, 0)],
    ],
)
def test_rejects_invalid_polygon_shapes(polygon):
    with pytest.raises(ValueError):
        valid_region(polygon=polygon)


@pytest.mark.parametrize(
    "polygon",
    [
        [(-0.1, 0), (1, 0), (1, 1)],
        [(0, 0), (1.1, 0), (1, 1)],
        [(0, 0), (float("nan"), 0), (1, 1)],
        [(0, 0), (float("inf"), 0), (1, 1)],
        [(0, 0), (True, 0), (1, 1)],
        [(0, 0), (1, 0, 0), (1, 1)],
    ],
)
def test_rejects_invalid_polygon_coordinates(polygon):
    with pytest.raises(ValueError):
        valid_region(polygon=polygon)


def test_accepts_multiple_regions_of_the_same_type_for_one_camera():
    first = valid_region(region_id="door-main", name="Main Door")
    second = valid_region(region_id="door-side", name="Side Door")
    assert first.camera_id == second.camera_id
    assert first.region_type == second.region_type == "door"
    assert first.region_id != second.region_id


def test_region_is_immutable_and_does_not_retain_mutable_polygon_input():
    polygon = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]
    region = valid_region(polygon=polygon)
    polygon[0] = (0.5, 0.5)
    assert region.polygon[0] == (0.1, 0.1)
