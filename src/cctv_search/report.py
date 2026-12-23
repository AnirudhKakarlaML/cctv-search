"""Local PDF export for a bounded range of indexed video samples."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from reportlab import __file__ as reportlab_file
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

for font, filename in (("Vera", "Vera.ttf"), ("VeraBold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(font, str(Path(reportlab_file).parent / "fonts" / filename)))

INK, MUTED, BLUE, RULE = "#14233C", "#496079", "#254FC4", "#DBE3EF"
W, H = A4


def stamp(seconds):
    minutes, tenth = divmod(round(seconds * 10), 600)
    return f"{minutes//60:02}:{minutes%60:02}:{tenth/10:04.1f}"


def note_lines(notes):
    """Fit even unbroken reference numbers inside the notes column."""
    remaining = " ".join(notes.split()) or "No notes added."
    while remaining:
        length = min(110, len(remaining))
        while pdfmetrics.stringWidth(remaining[:length], "Vera", 10) > W-76:
            length -= 1
        if length < len(remaining):
            space = remaining.rfind(" ", 0, length+1)
            if space >= length * .9:
                length = space
        yield remaining[:length]
        remaining = remaining[length:].lstrip()


def build_report(video, start, end, moment, frames, image_path, notes, events=()):
    """Frames use clip-relative seconds. All printed times use the recording clock."""
    selected = min(frames, key=lambda f: abs(start + f["time"] - moment), default=None)
    counts, visible, peaks = Counter(), Counter(), Counter()
    tracks = defaultdict(list)
    for frame in frames:
        current = Counter(obj["name"] for obj in frame["objects"])
        counts.update(current)
        visible.update(current.keys())
        peaks |= current
        for obj in frame["objects"]:
            if "track" in obj:
                tracks[obj["track"]].append((start + frame["time"], obj["name"]))

    buf = BytesIO()
    pdf = Canvas(buf, pagesize=A4)
    pdf.setTitle("JARVIS | CCTV analysis report")
    pdf.setAuthor("JARVIS")
    created = datetime.now(timezone.utc).strftime("%d %b %Y  %H:%M UTC")

    def text(x, top, value, size=10, color=INK, bold=False, right=False):
        pdf.setFont("VeraBold" if bold else "Vera", size)
        pdf.setFillColor(HexColor(color))
        draw = pdf.drawRightString if right else pdf.drawString
        draw(x, H-top, str(value))

    def rule(top):
        pdf.setStrokeColor(HexColor(RULE))
        pdf.line(38, H-top, W-38, H-top)

    def page(title):
        text(38, 41, "JARVIS   /   CCTV SEARCH", 10, BLUE, True)
        text(W-38, 41, created, 9, MUTED, right=True)
        rule(56)
        text(38, 96, title, 24, bold=True)
        name = " ".join(video.name.split())
        while pdfmetrics.stringWidth(name, "Vera", 10) > W-95:
            name = name[:-1]
        text(38, 119, name + ("..." if name != " ".join(video.name.split()) else ""), 10, MUTED)
        text(38, 140, f"Clip   {stamp(start)}  -  {stamp(end)}     /     {end-start:.1f} seconds", 10, BLUE, True)
        rule(792)
        text(38, 812, f"Recording  {video.id}   /   Times from the start of the video", 8, MUTED)
        text(W-38, 812, f"Page {pdf.getPageNumber()}", 9, INK, True, True)

    page("CCTV analysis report")
    pdf.setFillColor(HexColor("#EEF3FF"))
    pdf.roundRect(38, H-226, W-76, 64, 9, fill=1, stroke=0)
    for i, (value, label) in enumerate([(len(frames), "Samples"), (sum(counts.values()), "Detections"),
                                         (len(counts), "Object types"), (len(tracks), "Labeled tracks")]):
        x = 53 + i*128
        text(x, 191, value, 19, BLUE, True)
        text(x, 211, label, 9, MUTED)

    text(38, 254, "Selected evidence", 14, bold=True)
    if selected:
        text(W-38, 254, "Sample  " + stamp(start + selected["time"]), 10, BLUE, True, True)
    if selected and image_path and image_path.is_file():
        image = ImageReader(str(image_path))
        iw, ih = image.getSize()
        scale = min((W-76)/iw, 284/ih)
        x, y = (W-iw*scale)/2, H-409-ih*scale/2
        pdf.drawImage(image, x, y, iw*scale, ih*scale)
        pdf.setLineWidth(1.3)
        pdf.setStrokeColor(HexColor("#65FFCF"))
        for obj in selected["objects"]:
            l, t, r, b = obj["box"]
            pdf.rect(x+l*scale, y+(ih-b)*scale, (r-l)*scale, (b-t)*scale)
    else:
        text(38, 410, "No indexed image available in this range.", 11, MUTED)
    text(38, 573, f"Chosen time  {stamp(moment)}   /   Nearest indexed frame in this clip", 9, MUTED)
    if selected:
        labels = Counter(o["name"] for o in selected["objects"])
        summary = ", ".join(f"{name} ({n})" for name, n in labels.most_common(5))
        if len(labels) > 5:
            summary += f" and {len(labels)-5} more types"
        text(38, 593, summary or "No objects detected in this frame.", 9, INK, True)
    rule(610)
    text(38, 635, "Reviewer notes", 13, bold=True)
    for i, line in enumerate(note_lines(notes)):
        text(38, 656+i*12, line, 10)
    text(38, 771, "Automated observations can be wrong. Verify the original video before drawing conclusions.", 9, MUTED)

    pdf.showPage()
    page("Detection breakdown")
    text(38, 172, "Each detection is one box in one sample. The same object can appear repeatedly.", 10, MUTED)
    columns = (38, 209, 337, 462)

    def header(top, titles):
        for x, label in zip(columns, titles):
            text(x, top, label, 9, BLUE, True)
        rule(top+9)
        return top+28

    def row(top, values, titles, title):
        if top > 765:
            pdf.showPage()
            page(title + " (continued)")
            top = header(179, titles)
        for x, value in zip(columns, values):
            text(x, top, value)
        rule(top+8)
        return top+25

    titles = ("Object", "Samples seen", "Detections", "Peak per frame")
    top = header(205, titles)
    for name, count in counts.most_common():
        top = row(top, (name, visible[name], count, peaks[name]), titles, "Detections")
    if not counts:
        text(38, top, "No detections in the selected interval.", 10, MUTED)
        top += 25
    if top > 634:
        pdf.showPage()
        page("Tracking detail")
        top = 145
    text(38, top+20, "Track observations", 14, bold=True)
    text(38, top+42, "IDs use the most frequent label per track. Gaps may occur between sightings.", 10, MUTED)
    titles = ("Object and ID", "First seen", "Last seen", "Samples")
    top = header(top+73, titles)
    for track_id, sightings in tracks.items():
        times = [t for t, _ in sightings]
        name = Counter(label for _, label in sightings).most_common(1)[0][0]
        top = row(top, (f"{name} #{track_id}", stamp(min(times)), stamp(max(times)), len(times)),
                  titles, "Track observations")
    if not tracks:
        text(38, top, "No matching track IDs were available for these samples.", 10, MUTED)
    if events:
        pdf.showPage()
        page("Region events")
        text(38, 169, "Estimated crossings assume straight-line motion between sampled frames.", 10, MUTED)
        text(38, 187, "Confirm events in the recording. Track IDs are temporary.", 10, MUTED)
        titles = ("Region", "Event", "Object and ID", "Time")
        top = header(219, titles)
        for event in sorted(events, key=lambda e: e["timestamp_seconds"]):
            label = " ".join(event["region_name"].split())
            kind = event["event_type"].capitalize()
            if event.get("estimated"):
                kind += " (est.)"
            subject = f"{event['class_name']} #{event['track_id']}"
            while label:
                n = len(label)
                while pdfmetrics.stringWidth(label[:n], "Vera", 10) > 160:
                    n -= 1
                first = bool(kind)
                time = stamp(event["timestamp_seconds"]) if first else ""
                top = row(top, (label[:n], kind, subject, time), titles, "Region events")
                label, kind, subject = label[n:], "", ""
    pdf.save()
    return buf.getvalue()
