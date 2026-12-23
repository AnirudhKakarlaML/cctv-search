"""Temporal and spatial utilities for timestamped video observations."""
from .events import RegionEvent, detect_region_events
from .motion import MotionSummary, analyse_trajectory
from .observations import TrackObservation
from .regions import Camera, Region
from .trajectory import Trajectory, bbox_center, build_trajectories
from .windows import TemporalWindow, iter_sliding_windows

__all__ = [
    "Camera", "MotionSummary", "Region", "RegionEvent", "TemporalWindow",
    "TrackObservation", "Trajectory", "analyse_trajectory", "bbox_center",
    "build_trajectories", "detect_region_events", "iter_sliding_windows",
]
