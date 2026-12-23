# Temporal analysis in the JARVIS interface

PR #2 connects the temporal-analysis output produced during video ingestion to the existing browser interface. It does not replace or alter semantic-search ranking.

## UI-to-backend map

| Existing UI component | Backend contract | What the UI displays |
|---|---|---|
| Search result and Library video cards in `web/app.js` | `GET /temporal/{video_id}` | Expandable temporal-analysis section |
| Temporal summary | `window_count`, `track_observation_count`, `trajectories` | Window, observation and track counts |
| Track rows | `trajectories[].track_id`, `class_name`, `start_seconds`, `end_seconds`, `motion` | Object identity, time span, direction and average pixel speed |
| Region-event rows | `events[]` | Entry, exit and approach events with region name and timestamp |
| Starlette route in `jarvis.py` | `Pipeline.settings.temporal_dir/{video_id}.json` | Validates recording and returns persisted temporal payload |

The existing `/api/search`, `/api/upload`, `/api/clip`, `/library` and frame-preview routes retain their current responsibilities.

## Interpretation and current limits

- Track IDs are local to one processed video/tracking session; do not compare them across unrelated recordings.
- Direction follows image coordinates: right/down follow increasing pixel coordinates.
- Speed is pixels per second, not metres per second. Real-world speed requires camera calibration.
- Trajectories and motion summaries are generated when the detector supports tracking.
- The pipeline accepts camera and normalized polygon region configuration programmatically. The current upload form does not yet expose polygon drawing/configuration, so region events may be empty. The UI explains this rather than implying that no object approached a door.
- Sliding windows are counted during ingestion; individual window observations are not persisted. The UI displays the count, not per-window playback.
- Older recordings without temporal JSON return HTTP 404 from this endpoint; ordinary semantic search remains unaffected.

## Smoke test

1. Process a short video with tracking enabled.
2. Open Library and expand **Temporal analysis** for that recording.
3. Confirm track/window counts and track class, direction, time span and pixel speed.
4. Run an ordinary text search and expand the same section on a result. Semantic score and object detections should remain unchanged.
5. Remove the recording and confirm its temporal JSON is cleaned up with the existing pipeline.
6. Check a recording without temporal output; the disclosure should show a clear unavailable message without breaking the page.
