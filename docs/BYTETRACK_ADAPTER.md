# YOLO + ByteTrack integration

The project now runs Ultralytics' built-in ByteTrack from the existing YOLO model. It does not implement a second association algorithm or change ByteTrack's matching/ID logic.

## Per-video flow

1. Extracted frames are processed in timestamp order.
2. `ObjectDetector.track()` calls the existing YOLO model's `track()` method once per frame, using `tracker="bytetrack.yaml"` and `persist=True` so IDs persist between adjacent frames.
3. The detector resets Ultralytics tracker state before and after a video so track IDs do not leak between independent uploads.
4. `ByteTrackAdapter` maps each Ultralytics tracking Results object to validated `TrackObservation` records. It never invents IDs.
5. The pipeline builds camera-scoped trajectories, sliding windows and motion summaries. If a matching `Camera` and camera-specific `Region` polygons are supplied, it also detects entered, exited and approaching events.
6. A JSON summary is written to `data/temporal/<video_id>.json`.

## Configuration and API

Ultralytics is already a dependency in `requirements.txt`; its standard `bytetrack.yaml` configuration is used. No separate tracker package is required.

```python
from cctv_search.temporal import Camera, Region
from cctv_search.pipeline import Pipeline

camera = Camera(camera_id="north-gate", name="North gate",
                frame_width=1920, frame_height=1080)
regions = (
    Region(region_id="gate", camera_id="north-gate", name="Gate",
           region_type="entrance", polygon=((0.1, 0.2), (0.4, 0.2),
                                            (0.4, 0.9), (0.1, 0.9))),
)
pipeline.process_video(upload, "clip.mp4", camera=camera, regions=regions)
```

When no camera is supplied, the video content hash is used as a camera ID and trajectory/motion analysis still runs. Region events require a configured camera and polygons. Camera dimensions must match the video frame dimensions.

## Limitations

Tracking is performed on sampled frames, so ByteTrack associates only the frames produced by the configured extraction interval. Smaller intervals preserve more motion continuity but increase processing cost. Track IDs are local to one processed video/camera session; do not compare numeric IDs across uploads. Pixel speeds are not real-world speeds without camera calibration. The approach event is a geometric proximity heuristic, not intent recognition.
