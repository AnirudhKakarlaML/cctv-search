# YOLO + ByteTrack integration

The project uses Ultralytics' maintained ByteTrack implementation alongside the existing YOLO detector. It does not implement a second association algorithm or change ByteTrack's matching/ID logic.

## Per-video flow

1. Extracted frames are processed in timestamp order.
2. YOLO processes each batch once at the lower of the configured search confidence and ByteTrack's low threshold (normally 0.10).
3. Search keeps the original detector boxes at or above the search threshold (normally 0.35). ByteTrack receives the full batch in frame order, including empty frames.
4. Each video gets its own tracker. GPU transfers finish before tracking starts on a batch, so a smaller batch retry cannot advance the tracker twice.
5. ByteTrackAdapter maps each Ultralytics tracking Results object to validated TrackObservation records. It never invents IDs.
6. The pipeline builds camera-scoped trajectories, sliding windows and motion summaries. If a matching Camera and camera-specific Region polygons are supplied, it also detects entered, exited and approaching events.
7. A JSON summary is written to data/temporal/<video_id>.json.

## Search and tracking

A weak detection can help ByteTrack retain an existing ID without becoming a search result. Conversely, a strong detection can appear in search before ByteTrack confirms a new track. The two outputs share inference and are stored separately. The tracker uses the bundled Ultralytics configuration. Install the updated requirements (including the LAP solver) before processing videos.

## Configuration and API

Pass a Camera and its matching Region objects to Pipeline.process_video(..., camera=camera, regions=regions). If omitted, trajectory and motion summaries still run, while region events are skipped. Camera dimensions must match the source video frame dimensions.

## Limitations

Tracking is performed on sampled frames, so ByteTrack associates only the frames produced by the configured extraction interval. Smaller intervals preserve more motion continuity but increase processing cost. Track IDs are local to one processed video/camera session; do not compare numeric IDs across uploads. Pixel speeds are not real-world speeds without camera calibration. The approach event is a geometric proximity heuristic, not intent recognition.
