# Temporal and spatial analysis

The temporal package is connected to ingestion through batched YOLO inference shared by search and ByteTrack.

## Data flow

1. Video frames are extracted at the configured sampling interval.
2. Batched YOLO detection produces the original per-frame detections persisted for object search.
3. Ultralytics' built-in ByteTrack runs sequentially over the same frames.
4. ByteTrackAdapter maps tracker IDs, classes, confidence and pixel boxes to validated TrackObservation records.
5. Observations are grouped into camera-scoped trajectories, sliding time windows and pixel-space motion summaries.
6. Optional camera-specific normalized polygons enable entered, exited and approaching events.
7. The pipeline writes a per-video temporal summary to data/temporal/<video_id>.json.

## Modules

- observations.py: validated immutable tracker observation contract.
- windows.py: incremental overlapping timestamp windows.
- trajectory.py: group observations by camera-scoped track ID.
- motion.py: displacement, path length, speed and image-coordinate direction.
- regions.py: validated normalized polygons attached to a physical camera.
- events.py: entry, exit and geometric approach detection.
- tracking/bytetrack.py: adapter from Ultralytics tracking Results.

Pass a Camera and its matching Region objects to Pipeline.process_video(..., camera=camera, regions=regions). If omitted, motion/trajectory summaries still run, while region events are skipped.

## Limitations

Tracking runs on sampled frames, so the extraction interval controls motion continuity and compute cost. Track IDs are scoped to one video/camera processing session. Pixel speeds are not physical speeds without calibration. Approach is a geometric heuristic, not intent recognition.
