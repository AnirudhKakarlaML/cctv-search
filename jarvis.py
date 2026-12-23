"""Local JARVIS interface for the existing CCTV pipeline."""
import json
import os
import sqlite3
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from cctv_search.pipeline import Pipeline
from cctv_search.clips import make_clip

pipeline = Pipeline()
db = pipeline.database
settings = pipeline.settings
if any(settings.models_dir.glob("models--*/snapshots/*/*.bin")) or any(
        settings.models_dir.glob("models--*/snapshots/*/*.safetensors")):
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

lock = threading.Lock()
progress = {}
PORT = 8765
HOST = f"127.0.0.1:{PORT}"


def frame_rows(video, index):
    with sqlite3.connect(settings.db_path) as connection:
        connection.row_factory = sqlite3.Row
        return connection.execute(
            "SELECT id, path, timestamp FROM frames WHERE video_id=? AND embedding_row=?",
            (video, index)).fetchone()


def library(request):
    videos = [{"id": v.id, "name": v.name, "duration": v.duration,
               "count": v.frame_count, "size": f"{v.width} × {v.height}"}
              for v in db.list_videos()]
    return JSONResponse(dict(videos=videos, classes=db.list_classes()))



def temporal(request):
    """Return the persisted temporal analysis for one indexed recording."""
    video_id = request.path_params["video"]
    if video_id not in {video.id for video in db.list_videos()}:
        return PlainTextResponse("Recording unavailable", 404)
    path = settings.temporal_dir / f"{video_id}.json"
    if not path.is_file():
        return JSONResponse({"available": False, "message": "Temporal analysis is not available for this recording."}, status_code=404)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return PlainTextResponse("Temporal analysis could not be read", 500)
    return JSONResponse(payload)


def frame(request):
    row = frame_rows(**request.path_params)
    if not row:
        return PlainTextResponse("Frame unavailable", 404)
    return FileResponse(settings.data_dir / row["path"], media_type="image/jpeg",
                        headers={"X-Time": str(row["timestamp"])})


def search(data):
    query = data["query"].strip()
    if not query or len(query) > 500:
        raise ValueError("Enter a description of up to 500 characters.")
    with lock:
        ids = [v.id for v in db.list_videos() if not data["videos"] or v.id in data["videos"]]
        if not ids:
            return []
        results = pipeline.search(query, max(1, min(int(data["limit"]), 30)), ids,
                                  data["objects"], max(0, min(float(data["gap"]), 30)))
        with sqlite3.connect(settings.db_path) as conn:
            return [dict(id=r.video_id, time=r.timestamp, score=float(r.score),
                         index=conn.execute("SELECT embedding_row FROM frames WHERE id=?",
                                            (r.frame_id,)).fetchone()[0],
                         objects=[dict(name=d.class_name, score=float(d.confidence),
                                       box=list(map(float, d.box))) for d in r.detections])
                    for r in results]


def process(upload, interval, job):
    def report(stage, value):
        progress[job] = dict(stage=stage, value=value)
    report("Waiting to index", 0)
    try:
        with lock:
            return pipeline.process_video(upload.file, Path(upload.filename).name, interval, report)
    finally:
        progress.pop(job, None)


async def action(request):
    op = request.path_params["op"]
    try:
        if op == "upload":
            async with request.form(max_files=1) as form:
                file = form["file"]
                interval = float(form["interval"])
                if interval not in (.5, 1, 2, 5) or Path(file.filename).suffix.lower() not in (
                        ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"):
                    raise ValueError("Unsupported format or sampling interval.")
                return JSONResponse(await run_in_threadpool(process, file, interval, form["job"]))
        data = await request.json()
        if op == "report":
            content = await run_in_threadpool(pdf_report, data)
            return Response(content, media_type="application/pdf", headers={
                "Content-Disposition": 'attachment; filename="JARVIS-analysis.pdf"',
                "Cache-Control": "no-store",
            })
        if op == "search":
            return JSONResponse(await run_in_threadpool(search, data))
        if op == "remove":
            def remove():
                with lock:
                    if data["id"] in {v.id for v in db.list_videos()}:
                        pipeline.delete_video(data["id"])
            await run_in_threadpool(remove)
            return JSONResponse(True)
        if op == "clip":
            return JSONResponse(await run_in_threadpool(clip, data))
        return PlainTextResponse("Unknown operation", 404)
    except Exception as exc:
        return PlainTextResponse(str(exc) or "Operation failed", 400)


def playback_frames(video_id, start, end):
    """Keep empty samples so boxes disappear when an object leaves."""
    with sqlite3.connect(settings.db_path) as conn:
        rows = conn.execute("""
            SELECT f.frame_index, f.timestamp, d.class_name, d.x1, d.y1, d.x2, d.y2
            FROM frames f LEFT JOIN detections d ON d.frame_id=f.id
            WHERE f.video_id=? AND f.timestamp BETWEEN ? AND ?
            ORDER BY f.timestamp, d.id
        """, (video_id, start - 5, end + 5)).fetchall()
    samples = {}
    for index, timestamp, name, *box in rows:
        sample = samples.setdefault(index, dict(time=timestamp-start, objects=[]))
        if name:
            sample["objects"].append(dict(name=name, box=box))

    # Link saved search boxes to their nearest matching ByteTrack observation.
    path = settings.temporal_dir / f"{video_id}.json"
    if path.exists():
        try:
            observations = json.loads(path.read_text(encoding="utf-8"))["observations"]
            for obs in observations:
                sample = samples.get(obs["frame_index"])
                if sample is None:
                    continue
                candidates = [obj for obj in sample["objects"]
                              if obj["name"] == obs["class_name"] and "track" not in obj]
                if candidates:
                    def overlap(obj):
                        x, y, r, b = obj["box"]
                        u, v, s, t = obs["bbox"]
                        area = max(0, min(r, s)-max(x, u))*max(0, min(b, t)-max(y, v))
                        return area / max(1, (r-x)*(b-y)+(s-u)*(t-v)-area)
                    best = max(candidates, key=overlap)
                    if overlap(best) >= 0.5:
                        best["track"] = obs["track_id"]
        except (OSError, ValueError, KeyError, TypeError):
            pass  # Older recordings can still use their detector boxes.
    return list(samples.values())


def pdf_report(data):
    from cctv_search.report import build_report

    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 400:
        raise ValueError("Use up to 400 characters for notes.")
    with lock:
        video = next((v for v in db.list_videos() if v.id == data["id"]), None)
        if not video:
            raise ValueError("Recording unavailable")
        start, end, moment = (float(data[k]) for k in ("start", "end", "moment"))
        if not (0 <= start <= moment <= end <= video.duration and 0 < end-start <= 120.001):
            raise ValueError("Choose a valid clip of up to 120 seconds.")
        frames = [f for f in playback_frames(video.id, start, end)
                  if 0 <= f["time"] <= end-start]
        with sqlite3.connect(settings.db_path) as conn:
            row = conn.execute("""
                SELECT path FROM frames WHERE video_id=? AND timestamp BETWEEN ? AND ?
                ORDER BY abs(timestamp-?), timestamp LIMIT 1
            """, (video.id, start, end, moment)).fetchone()
        return build_report(video, start, end, moment, frames,
                            settings.data_dir / row[0] if row else None, notes)


def clip(data):
    with lock:
        v = next((v for v in db.list_videos() if v.id == data["id"]), None)
        if not v:
            raise ValueError("Recording unavailable")
        t = min(v.duration, max(0, float(data["time"])))
        start = max(0, t - min(60, max(0, float(data["before"]))))
        end = min(v.duration, t + min(60, max(1, float(data["after"]))))
        path = make_clip(v.path, settings.clips_dir, start, end)
        return dict(url="/clips/" + path.name, start=start, end=end,
                    width=v.width, height=v.height, frames=playback_frames(v.id, start, end))


routes = [
    Route("/library", library),
    Route("/frame/{video}/{index:int}", frame),
    Route("/temporal/{video}", temporal),
    Route("/progress/{job}", lambda r: JSONResponse(progress.get(r.path_params["job"]))),
    Route("/api/{op}", action, methods=["POST"]),
    Mount("/clips", StaticFiles(directory=settings.clips_dir)),
    Mount("/", StaticFiles(directory=ROOT / "web", html=True)),
]
site = Starlette(routes=routes)


async def app(scope, receive, send):
    if scope["type"] == "http":
        headers = dict(scope["headers"])
        if (headers.get(b"host") != HOST.encode() or
                headers.get(b"origin", b"http://" + HOST.encode()) != b"http://" + HOST.encode()
                or headers.get(b"sec-fetch-site") == b"cross-site"):
            return await PlainTextResponse("Local access only", 403)(scope, receive, send)
    await site(scope, receive, send)


if __name__ == "__main__":
    import socket
    import urllib.request
    url = "http://" + HOST
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", PORT))
    except OSError:
        with urllib.request.urlopen(url, timeout=3) as response:
            if b"<title>JARVIS" not in response.read(1024):
                raise RuntimeError("Port 8765 is already in use.")
        webbrowser.open(url)
        sys.exit(0)
    sock.listen(128)
    print("JARVIS is running at", url, " • Close this window to stop.")
    if not os.getenv("JARVIS_NO_BROWSER"):
        webbrowser.open(url)
    uvicorn.Server(uvicorn.Config(app, access_log=False, ws="none")).run(sockets=[sock])
