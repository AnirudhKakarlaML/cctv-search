"""Streamlit app. Start it with run.bat (Windows) or: streamlit run app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import cv2
import streamlit as st

from cctv_search.clips import make_clip
from cctv_search.pipeline import Pipeline
from cctv_search.utils import format_timestamp, pick_device, read_image

VIDEO_TYPES = ["mp4", "avi", "mov", "mkv", "m4v", "webm"]

st.set_page_config(page_title="CCTV Search", page_icon=":material/videocam:", layout="wide")


@st.cache_resource(show_spinner=False)
def get_pipeline() -> Pipeline:
    return Pipeline()


pipeline = get_pipeline()


def draw_boxes(result):
    """Return the result's frame as RGB with its detections drawn on it."""
    image = read_image(result.frame_path)
    scale = max(image.shape[1] / 900, 0.6)
    for item in result.detections:
        x1, y1, x2, y2 = (round(value) for value in item.box)
        label = f"{item.class_name} {item.confidence:.0%}"
        thickness = max(round(2 * scale), 1)
        cv2.rectangle(image, (x1, y1), (x2, y2), (60, 190, 255), thickness)
        (width, height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5 * scale, 1)
        top = max(y1 - height - 6, 0)
        cv2.rectangle(image, (x1, top), (x1 + width + 6, top + height + 6), (60, 190, 255), -1)
        cv2.putText(image, label, (x1 + 3, top + height + 2), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5 * scale, (20, 20, 20), 1, cv2.LINE_AA)
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def object_summary(detections) -> str:
    counts: dict[str, int] = {}
    for item in detections:
        counts[item.class_name] = counts.get(item.class_name, 0) + 1
    return ", ".join(f"{count} {name}" for name, count in counts.items()) or "no known objects"


@st.dialog("Inspect the original video", width="medium")
def inspect(result, duration: float):
    st.markdown(f"**{result.video_name}** at **{format_timestamp(result.timestamp)}**")
    before, after = st.columns(2)
    seconds_before = before.slider("Seconds before", 0, 60, 5)
    seconds_after = after.slider("Seconds after", 1, 60, 10)
    start = max(result.timestamp - seconds_before, 0)
    end = max(min(result.timestamp + seconds_after, duration), start + 0.5)
    try:
        with st.spinner("Preparing clip"):
            clip = make_clip(result.video_path, pipeline.settings.clips_dir, start, end)
    except RuntimeError as error:
        st.error(str(error))
        return
    st.video(str(clip), autoplay=True, muted=True)
    st.caption(f"Showing {format_timestamp(start)} to {format_timestamp(end)}. "
               f"The match is {result.timestamp - start:.0f} seconds into this clip.")
    st.download_button("Download clip", clip.read_bytes(), mime="video/mp4",
                       file_name=f"{Path(result.video_name).stem}_{int(result.timestamp)}s.mp4")
    if result.detections:
        st.dataframe([{"Object": d.class_name, "Confidence": f"{d.confidence:.0%}"}
                      for d in result.detections], hide_index=True)


# ---------- Sidebar: add and manage videos ----------
with st.sidebar:
    st.header("Videos")
    st.session_state.setdefault("upload_key", 0)
    uploads = st.file_uploader("Upload footage", type=VIDEO_TYPES, accept_multiple_files=True,
                               key=f"upload_{st.session_state.upload_key}")
    interval = st.select_slider(
        "Take one frame every", options=[0.5, 1.0, 2.0, 5.0], value=1.0,
        format_func=lambda seconds: f"{seconds:g} s",
        help="Shorter catches brief events. Longer is faster for long recordings.")
    if st.button("Process videos", type="primary", disabled=not uploads, width="stretch"):
        failures = []
        for upload in uploads:
            bar = st.progress(0.0, text=upload.name)
            try:
                pipeline.process_video(
                    upload, upload.name, interval,
                    lambda stage, fraction: bar.progress(
                        min(fraction, 1.0), text=f"{upload.name}: {stage}"))
            except Exception as error:
                failures.append(f"{upload.name}: {error}")
            bar.empty()
        st.session_state.failures = failures
        st.session_state.pop("results", None)
        st.session_state.upload_key += 1  # empties the uploader
        st.rerun()
    for failure in st.session_state.get("failures", []):
        st.error(failure)

    videos = pipeline.database.list_videos()
    if videos:
        st.divider()
    for video in videos:
        text, action = st.columns([5, 1], vertical_alignment="center")
        text.markdown(f"**{video.name}**")
        text.caption(f"{format_timestamp(video.duration)} long, {video.frame_count} frames indexed")
        with action.popover("", icon=":material/delete:", help="Remove this video"):
            st.write("Remove this video from the app? Your original file is not touched.")
            if st.button("Remove", key=f"remove_{video.id}"):
                pipeline.delete_video(video.id)
                st.session_state.pop("results", None)
                st.rerun()
    st.divider()
    device = "GPU" if pick_device() == "cuda" else "CPU"
    st.caption(f"Running on {device}. Footage stays on this computer.")

# ---------- Main: search ----------
st.title("CCTV Search")
if not videos:
    st.info("Upload a video in the sidebar and press **Process videos**. Then search it here.")
    st.stop()

with st.form("search", border=False):
    box, button = st.columns([6, 1], vertical_alignment="bottom")
    query = box.text_input("Describe what you are looking for",
                           placeholder="a person carrying a black backpack")
    submitted = button.form_submit_button("Search", type="primary", width="stretch")
    with st.expander("Filters"):
        first, second, third = st.columns(3)
        chosen = first.multiselect("Videos", videos, format_func=lambda video: video.name,
                                   placeholder="All videos")
        classes = second.multiselect("Must contain", pipeline.database.list_classes(),
                                     placeholder="Any object",
                                     help="Keeps only frames where YOLO detected all of these.")
        top_k = third.slider("Number of results", 3, 30, 9, step=3)
        min_gap = third.slider("Seconds between results", 0, 30, 3,
                               help="Stops one moment from filling the whole page.")
        weak = st.checkbox("Show the closest frames even if nothing matches")

if submitted:
    if query.strip():
        try:
            with st.spinner("Searching"):
                st.session_state.results = pipeline.search(
                    query, top_k, [video.id for video in chosen] or None, classes, min_gap,
                    include_weak=weak)
                st.session_state.weak = weak
                st.session_state.query = query.strip()
        except Exception as error:
            st.session_state.pop("results", None)
            st.error(f"Search failed: {error}")
    else:
        st.warning("Type what you are looking for first.")

results = st.session_state.get("results")
if results is None:
    st.stop()
if not results:
    st.info(f"No clear match for “{st.session_state.query}”. Try other words, remove a filter, "
            "or tick **Show the closest frames even if nothing matches** under Filters.")
    st.stop()

heading, option = st.columns([4, 1], vertical_alignment="bottom")
heading.subheader(f"{'Closest frames' if st.session_state.weak else 'Matches'} for “{st.session_state.query}”")
show_boxes = option.toggle("Show objects", value=True)
st.caption("Higher similarity means a closer match. Scores rarely pass 0.35, so compare them with "
           "each other. Always check the video.")

durations = {video.id: video.duration for video in videos}
for row in range(0, len(results), 3):
    for column, result in zip(st.columns(3), results[row:row + 3]):
        with column.container(border=True):
            st.image(draw_boxes(result) if show_boxes else str(result.frame_path),
                     width="stretch")
            st.markdown(f"**{format_timestamp(result.timestamp)}** in {result.video_name}")
            st.caption(f"Similarity {result.score:.3f}. Found: {object_summary(result.detections)}")
            if st.button("Watch this moment", key=f"inspect_{result.frame_id}", width="stretch"):
                inspect(result, durations[result.video_id])
