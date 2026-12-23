# Temporal and spatial analysis

The temporal package is independent of the detector and tracker. Its shared TrackObservation contract contains frame_index, timestamp_seconds, track_id, class_name, confidence, and pixel bbox=(x1,y1,x2,y2).

## Data flow

The tracker owner runs the existing YOLO + ByteTrack implementation and passes one tracking result per sampled ExtractedFrame to ByteTrackAdapter. The adapter maps existing IDs and boxes into TrackObservation. The resulting observations can be grouped into trajectories, split into sliding windows, analysed for motion, and compared with camera-specific regions.

## ByteTrack ownership

The adapter does not instantiate, configure, or modify ByteTrack. It does not invent IDs. Non-empty detection output without IDs is rejected, preventing ordinary YOLO detections from being mistaken for tracked objects. The adapter accepts the standard Ultralytics Results shape: boxes.xyxy, boxes.id, boxes.cls, boxes.conf, and names. If the teammate's wrapper uses a different shape, only the adapter should be adjusted.

## Modules

- windows.py: incremental overlapping timestamp windows; half-open intervals; sorted input required.
- observations.py: validated, immutable tracker observation contract.
- trajectory.py: group observations by camera-scoped track ID and sort by timestamp.
- motion.py: pixel displacement, path length, speed and image-coordinate direction.
- regions.py: validated normalized polygons attached to a physical camera.
- events.py: geometric entered, exited and approaching events.

## Important limitations

Track IDs are only meaningful within a camera/tracker session. Pixel speeds are not physical speeds without camera calibration. Entry and exit are based on sampled bounding-box centres; approach is a simple geometric distance heuristic, not intent recognition. Track fragmentation and ID switches remain tracker limitations.

## Current integration boundary

The repository's current committed pipeline has YOLO detection but does not yet expose ByteTrack results. This change provides the adapter and independent temporal library without altering ObjectDetector or Pipeline behaviour. The tracker owner can call the adapter at their existing tracking call site once that code is committed.
