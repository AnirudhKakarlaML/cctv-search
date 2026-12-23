# Temporal and spatial analysis

The temporal package is connected to the ingestion pipeline through the YOLO + ByteTrack stage.

## Data flow

1. Video frames are extracted at the configured sampling interval.
2. The existing YOLO model runs Ultralytics' built-in ByteTrack sequentially over those frames.
3. `ByteTrackAdapter` maps tracker IDs, classes, confidence and pixel boxes to validated `TrackObservation` records.
4. Observations are grouped into camera-scoped trajectories, sliding time windows and pixel-space motion summaries.
5. Optional camera-specific normalized polygons enable entered, exited and approaching events.
6. The pipeline writes a per-video temporal summary to `data/temporal/<video_id>.json`.

## Modules

- `observations.py`: validated immutable tracker observation contract.
- `windows.py`: incremental overlapping timestamp windows.
- `trajectory.py`: group observations by camera-scoped track ID.
- `motion.py`: displacement, path length, speed and image-coordinate direction.
- `regions.py`: validated normalized polygons attached to a physical camera.
- `events.py`: entry, exit and geometric approach detection.
- `tracking/bytetrack.py`: adapter from Ultralytics tracking Results.

## Camera configuration

Pass a `Camera` and its matching `Region` objects to `Pipeline.process_video(..., camera=camera, regions=regions)`. If omitted, motion/trajectory summaries still run, while region events are skipped. The camera dimensions must match the source video dimensions.

## Limitations

Tracking runs on sampled frames, so the extraction interval controls motion continuity and compute cost. Track IDs are scoped to one camera/video processing session. Pixel speeds are not physical speeds without calibration. Approach is a geometric heuristic, not intent recognition.
