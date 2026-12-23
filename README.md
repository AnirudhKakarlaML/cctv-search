# JARVIS · CCTV Search

Find a moment in local video recordings using a plain-English description. JARVIS ranks frames, displays detected objects, and lets you play or export a clip around a match.

[Setup](#start-on-windows) · [Tech stack](#tech-stack) · [Search flow](#how-a-search-works) · [Project map](#project-map) · [Local data](#local-data) · [Settings](#settings) · [Tests](#tests)

## Review movement and region events

In **Library**, select **Draw entry / exit regions**. Click at least three corners on the reference frame, enter a name, select the area type and click **Add region**. Repeat for additional areas, then select **Save regions & update timeline**. Saving uses the existing tracks. Recordings without stored observations need reprocessing first. Regions belong to the current recording index, so reprocessing or deleting it clears the regions.

Choose **Open activity timeline** and filter by **Region events**. Click an event, then an evidence frame to open playback. Events use the center of a tracked box. An estimated crossing assumes straight-line movement between samples. Gaps longer than 5.1 seconds are skipped. Verify detections and movement against the recording.

PDF exports include a region events page when events fall within the selected clip. Estimated crossings appear with an (est.) label.

## Export a PDF report

Open a recording or search result. Select a moment, adjust the clip range and click **Update clip**. Choose **PDF report**, optionally enter reviewer notes, then select **Download PDF report**. Run **setup.bat** once after upgrading to install ReportLab.

The report uses the selected timeline moment and the nearest indexed image in the clip. Times are relative to the original recording. A detection counts one box in one sampled frame. Tracking IDs are local to a recording and can split or change. Always verify observations in the source video. The PDF contains footage and notes, so share it carefully. JARVIS generates it in memory on your computer.

## Start on Windows

1. Install Git and Python 3.12. Open a terminal where you want to store the project.
2. Clone the repository.

```sh
git clone https://github.com/AnirudhKakarlaML/cctv-search.git cctv-search
cd cctv-search
```

3. Double-click **setup.bat** once. It creates a Python environment, installs dependencies and runs the tests. Allow several GB for PyTorch. Internet access is needed for installation and the first model download.
4. Double-click **run.bat**. Keep the terminal open. If the browser doesn't open, visit [JARVIS on this computer](http://127.0.0.1:8765/).
5. Choose **Add footage**, pick a recording you have permission to use and select **Process videos**. Try a search such as “person carrying a black backpack”. Select a result to review or download the clip.

The header controls switch between light and dark mode and pause motion. The 3D lens uses WebGL 2 and falls back to a still image. Three.js is bundled in `web/` with its license. No Node installation is needed to run the app.

Windows keeps the environment, recordings, model files and search index in `%LOCALAPPDATA%\cctv-search`. Each teammate starts with their own library. The older Streamlit interface is available through `run-streamlit.bat`. Use one interface at a time when indexing.

## macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python jarvis.py
```

The default library is in `data/` inside the project when running Python directly.

## Working together

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the branch, test and pull request workflow. Keep recordings, screenshots of footage, private settings and model files out of Git.

## Tech stack

| Layer | Technology | Role in JARVIS |
|---|---|---|
| Browser interface | HTML5, CSS, vanilla JavaScript | Uploads, search, filters, themes, motion controls and clip playback. The browser draws object boxes with Canvas 2D. |
| 3D graphics | Three.js r169, WebGL 2, GLSL | Renders the interactive lens, glass reflections and lighting. The bundled library works offline. |
| Nova assistant | JavaScript, TF-IDF weighting and cosine similarity | Matches a question to example questions and returns a prepared answer or shortcut. Nova runs in the browser without an LLM or API key. |
| Local web server | Python, Starlette, Uvicorn, python-multipart | Serves the web interface, accepts video uploads and exposes the search and clip API on port 8765. |
| Video and image processing | OpenCV, Pillow | OpenCV decodes recordings and samples JPEG frames. Pillow loads images for OpenCLIP. |
| Model runtime | PyTorch, torchvision | Runs inference on an available CUDA GPU or the CPU. The batch runner retries with smaller batches if CUDA runs out of memory. |
| Object detection | Ultralytics YOLO11n | Predicts object classes, confidence scores and bounding boxes for each sampled frame. |
| Text and image search | OpenCLIP (`open_clip_torch`), ViT-B/32 | Encodes images and text into the same vector space. The default model produces 512 values per vector. |
| Index and ranking | SQLite, Python `sqlite3`, NumPy | SQLite stores metadata and detections. NumPy stores frame vectors and calculates cosine similarity. |
| Clip export | FFmpeg via `imageio-ffmpeg` | Cuts a time range from the recording and encodes H.264 MP4 with AAC audio when audio is present. |
| Alternate interface | Streamlit | Runs the older interface against the same Python pipeline. |
| Setup and testing | Windows batch scripts, Python `venv`, pip, pytest | Creates the environment, installs dependencies and tests the pipeline with generated footage and fake models. |

See [requirements.txt](requirements.txt) for runtime packages and [requirements-dev.txt](requirements-dev.txt) for test dependencies. The web interface runs directly from the files in [web/](web/), with no Node.js build step.

## How a search works

Suppose you search for **“a person carrying a red backpack”**.

1. **Index the recording.** OpenCV samples frames at your chosen interval. YOLO records objects in each frame, and OpenCLIP converts each frame into a vector. JARVIS saves the results locally so later searches can reuse them.
2. **Filter the candidates.** If you select a recording and require both `person` and `backpack`, SQLite returns only frames from that recording where YOLO detected both. Leave object filters empty if detections are missing.
3. **Rank the frames.** OpenCLIP encodes your description. NumPy compares it with candidate frame vectors and sorts the results by cosine similarity. The minimum gap suppresses nearby matches from the same recording.
4. **Drop frames that do not fit.** JARVIS also compares each frame with a list of everyday scenes. If one describes the frame clearly better than your words, the frame is left out. If no frame is left, you see **No clear match**, with a button to show the closest frames anyway. A detected object that your search names, such as “bicycle”, counts as a match. Searches about guns must also look like someone holding a gun.
5. **Review the evidence.** Select a timestamp, adjust the seconds before and after it, then preview or download the clip. A high similarity score indicates a closer match to your words. Verify the actual event in the video.

**Search and Ask Nova serve different purposes.** Type a scene description into Search to find frames. Ask Nova a question like “How do I export a clip?” for instructions. Nova can report the current recording and frame counts. It does not inspect the video itself.

## Project map

### Website and assistant

| File | What to edit here |
|---|---|
| [web/index.html](web/index.html) | Page structure, navigation, search field, upload dialog, filters, clip viewer and Nova panel. |
| [web/style.css](web/style.css) | Light and dark themes, responsive layouts, transitions, and reduced-motion styles. |
| [web/app.js](web/app.js) | Upload progress, API calls, search results, library, history, detection overlays and clip controls. |
| [web/lens.js](web/lens.js) | 3D lens geometry, shaders, assembly animation and pointer interaction. |
| [web/nova-model.js](web/nova-model.js) | Nova’s example questions, matching logic, answers and follow-up rules. Start here to teach Nova a new topic. |
| [web/nova.js](web/nova.js) | Chat messages, suggested questions and buttons that open JARVIS controls. |
| [web/nova.css](web/nova.css) | Chat layout, floating launcher, message bubbles and animations. |
| [web/lens.png](web/lens.png) and [web/camera.png](web/camera.png) | Lens fallback image and earlier camera artwork. |
| [web/three.js](web/three.js) and [license](web/three-LICENSE.txt) | Bundled Three.js dependency and its license. Make scene changes in `lens.js`. |

### Python backend

The main entry point is [jarvis.py](jarvis.py). It starts the local server and connects browser requests to [src/cctv_search/](src/cctv_search/).

| Path inside `src/cctv_search/` | Responsibility |
|---|---|
| [pipeline.py](src/cctv_search/pipeline.py) | Coordinates uploads, indexing, progress updates, model loading, search and removal. |
| [ingestion/extractor.py](src/cctv_search/ingestion/extractor.py) | Reads video metadata and saves sampled frames with timestamps. |
| [detection/detector.py](src/cctv_search/detection/detector.py) | Runs YOLO in batches and returns detections for each frame. |
| [embeddings/embedder.py](src/cctv_search/embeddings/embedder.py) | Loads OpenCLIP and creates normalized vectors for images and text. |
| [storage/database.py](src/cctv_search/storage/database.py) | Defines the SQLite schema and queries videos, frames, timestamps and detected objects. |
| [storage/vectors.py](src/cctv_search/storage/vectors.py) | Reads, writes and deletes one NumPy vector matrix per recording. |
| [search/engine.py](src/cctv_search/search/engine.py) | Scores candidates, applies the minimum time gap and returns the best matches. |
| [search/relevance.py](src/cctv_search/search/relevance.py) | Decides whether a frame really shows the search text. Edit the list of everyday scenes here. |
| [clips.py](src/cctv_search/clips.py) | Runs FFmpeg and caches exported clips. |
| [models.py](src/cctv_search/models.py) | Defines the shared data types for frames, detections and search results. |
| [config.py](src/cctv_search/config.py) | Sets model names, batch sizes, confidence thresholds and storage paths. |
| [utils.py](src/cctv_search/utils.py) | Handles image files, device selection, batch retries and timestamp formatting. |

### Launchers, tests and collaboration

| Path | Purpose |
|---|---|
| [setup.bat](setup.bat) | One-time Windows setup. Checks Python, selects the PyTorch build, installs packages and runs tests. |
| [run.bat](run.bat) | Starts the main JARVIS interface using the Windows virtual environment. |
| [run-streamlit.bat](run-streamlit.bat), [app.py](app.py), [.streamlit/config.toml](.streamlit/config.toml) | Launcher, application and settings for the older Streamlit interface. |
| [tests/](tests/) and [pytest.ini](pytest.ini) | Tests for extraction, detection, embeddings, storage, ranking and the full Python pipeline. [conftest.py](tests/conftest.py) generates the test media. |
| [.gitignore](.gitignore) and [.gitattributes](.gitattributes) | Exclude local data and set Git file handling and line endings. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branch, test and pull request instructions for teammates. |

## Local data

The Windows launchers default to `%LOCALAPPDATA%\cctv-search\data`. Running Python directly defaults to `data/` in the repository. Set `CCTV_DATA_DIR` to override either location. These files stay on the machine that processed the videos.

| Generated path | Contents |
|---|---|
| `videos/` | Local copies of uploaded recordings. |
| `frames/` | Sampled JPEGs used for previews and indexing. |
| `index.db` | SQLite database linking recordings, timestamps, detections and vector rows. |
| `embeddings/` | One `.npy` matrix per recording. |
| `models/` | Downloaded YOLO and OpenCLIP weights and model cache. |
| `clips/` | MP4 clips generated for playback or download. |

## Use it from Python

```python
import sys; sys.path.insert(0, "src")
from cctv_search.pipeline import Pipeline

pipeline = Pipeline()
with open("gate.mp4", "rb") as video:
    pipeline.process_video(video, "gate.mp4")
for result in pipeline.search("a red car", top_k=5):
    print(result.score, result.video_name, result.timestamp)
```

## Settings

Set environment variables before starting the app. Defaults are defined in [config.py](src/cctv_search/config.py).

| Variable | Default | Meaning |
|---|---|---|
| `CCTV_DATA_DIR` | `data/` (`run.bat` changes it, see above) | where everything is stored |
| `CCTV_YOLO_MODEL` | `yolo11n.pt` | YOLO model file |
| `CCTV_CLIP_MODEL` | `ViT-B-32` | OpenCLIP architecture |
| `CCTV_CLIP_PRETRAINED` | `laion2b_s34b_b79k` | Pretrained weight tag or local weights path |
| `CCTV_DETECTION_CONFIDENCE` | `0.35` | lower finds more objects, with more mistakes |
| `CCTV_DETECTION_BATCH` | `16` | halved automatically if the GPU runs out of memory |
| `CCTV_EMBEDDING_BATCH` | `32` | same |
| `CCTV_MATCH_MARGIN` | `0.0` | How closely a frame must fit a search. Raise it (for example `0.01`) for fewer false matches, lower it (`-0.02`) for fewer missed ones. The default was tuned for the default CLIP weights, so check it again if you change them. |

If you change the CLIP model, process your videos again.

## Tests

Run these commands from the repository root after setup. The Python tests use generated media and fake models, so they don’t download model weights.

**Windows PowerShell**

```powershell
& "$env:LOCALAPPDATA\cctv-search\venv\Scripts\python.exe" -m pytest -q
```

**macOS or Linux** with the virtual environment active

```sh
python -m pytest -q
```

For frontend changes, also check both themes, ask Nova how to upload a video, run a search and preview a clip.

## Known limits

- Search looks at single frames. It cannot yet answer questions about behaviour over time, such as
  "bag left unattended". That needs object tracking.
- The match check is not perfect. Small details, such as glasses or a distant van, can be missed, and
  a wrong frame can still get through. **No clear match** does not prove that something did not happen.
- CLIP sees the whole frame at a small size, so tiny or distant objects are easy to miss. The
  "Must contain" filter helps.
- YOLO11n knows 80 everyday classes and makes mistakes on small objects.
- Ultralytics YOLO is AGPL-3.0 licensed. Check the terms before using it in a closed-source product.
