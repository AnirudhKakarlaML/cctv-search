# YOLO + ByteTrack integration

The project uses Ultralytics' maintained ByteTrack implementation alongside the existing YOLO detector. It does not implement a second association algorithm or change ByteTrack's matching/ID logic.

## Per-video flow

1. Extracted frames are processed in timestamp order.
2. The ordinary detection pass runs batched YOLO inference and supplies the detection records persisted for object search.
3. A separate tracking pass calls the existing YOLO model's track method once per frame, using the standard bytetrack.yaml tracker and persistent state.
4. Tracker state is reset before and after a video so IDs do not leak between independent uploads.
5. ByteTrackAdapter maps each Ultralytics tracking Results object to validated TrackObservation records. It never invents IDs.
6. The pipeline builds camera-scoped trajectories, sliding windows and motion summaries. If a matching Camera and camera-specific Region polygons are supplied, it also detects entered, exited and approaching events.
7. A JSON summary is written to data/temporal/<video_id>.json.

## Why detection and tracking are separate

ByteTrack may filter detections while associating tracks, especially for objects that do not become confirmed tracks. Persisting those tracked Results as ordinary detections could silently change object-search results. The pipeline therefore runs the original batched detection pass for search records and a separate sequential tracking pass for temporal observations. This costs an additional YOLO inference pass during ingestion, but preserves existing detection semantics.

## Configuration and API

Ultralytics is already a dependency in requirements.txt; its standard ByteTrack configuration is used. No separate tracker package is required.

Pass a Camera and its matching Region objects to Pipeline.process_video(..., camera=camera, regions=regions). If omitted, trajectory and motion summaries still run, while region events are skipped. Camera dimensions must match the source video frame dimensions.

## Limitations

Tracking is performed on sampled frames, so ByteTrack associates only the frames produced by the configured extraction interval. Smaller intervals preserve more motion continuity but increase processing cost. Track IDs are local to one processed video/camera session; do not compare numeric IDs across uploads. Pixel speeds are not real-world speeds without camera calibration. The approach event is a geometric proximity heuristic, not intent recognition.
