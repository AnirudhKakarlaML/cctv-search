# JARVIS · CCTV Search

Find a moment in local video recordings using a plain-English description. JARVIS ranks frames, displays detected objects, and lets you play or export a clip around a match.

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

## How it works

```
video -> ingestion -> detection  (YOLO11n)  -> SQLite     \
                   -> embeddings (OpenCLIP) -> .npy files  -> search -> JARVIS
```

| Part | Folder | Main class | Input -> output |
|---|---|---|---|
| Frame extraction | `ingestion/` | `extract_frames` | video -> `ExtractedFrame` list |
| 1. Detection | `detection/` | `ObjectDetector` | frames -> `FrameDetections` list |
| 2. Embeddings | `embeddings/` | `ClipEmbedder` | images or text -> unit vectors (512 numbers) |
| 3. Storage | `storage/` | `Database`, `VectorStore` | saves videos, frames, detections, vectors |
| 3. Search | `search/` | `SearchEngine` | query vector -> ranked `SearchResult` list |
| 4. Integration | `pipeline.py`, `clips.py`, `jarvis.py`, `web/` | `Pipeline` | connects everything, plus the interface |

The pipeline modules are in `src/cctv_search/`. The local server is in `jarvis.py` and the browser interface is in `web/`. The types passed between parts are in `models.py`. Any
part can be replaced as long as it returns the same types.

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

Set these as environment variables. The full list is in `config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `CCTV_DATA_DIR` | `data/` (`run.bat` changes it, see above) | where everything is stored |
| `CCTV_DETECTION_CONFIDENCE` | `0.35` | lower finds more objects, with more mistakes |
| `CCTV_DETECTION_BATCH` | `16` | halved automatically if the GPU runs out of memory |
| `CCTV_EMBEDDING_BATCH` | `32` | same |

If you change the CLIP model, process your videos again.

## Tests

`python -m pytest`. They use fake models, so they need no downloads and take a few seconds.

## Known limits

- Search looks at single frames. It cannot yet answer questions about behaviour over time, such as
  "bag left unattended". That needs object tracking.
- CLIP sees the whole frame at a small size, so tiny or distant objects are easy to miss. The
  "Must contain" filter helps.
- YOLO11n knows 80 everyday classes and makes mistakes on small objects.
- Ultralytics YOLO is AGPL-3.0 licensed. Check the terms before using it in a closed-source product.
