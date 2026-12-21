"""Assemble the Showcase videos (media only; Pillow + numpy + ffmpeg, no engine).

    python -I make_videos.py cards
        Title card, mutation card, end card and the caption overlays (Inter, drawn by Pillow) -> Portfolio/Video/_parts/
    python -I make_videos.py retime
        Portfolio/Video/_capture/gameplay_raw.mkv (every frame the game presented, with the time it reached the desktop;
        capture_gameplay.py) -> gameplay_60.mkv: the same frames, in order, at a constant 60 fps, plus gameplay_60.json with
        the frame-pacing numbers and the injected steps on the new time line.
    python -I make_videos.py gameplay
        Portfolio/Video/TestTrust_Gameplay_1080p60.mp4: gameplay_60.mkv (1920x1080, 60 fps) with a label for the injected
        step on screen (placed at the step times the game logged) and a note that its timings are illustrative; ambience
        only. Then counts the repeated frames of the finished file (gameplay_repeats.json); it must pass the smoothness rule.
    python -I make_videos.py cinematic
        Portfolio/Video/TestTrust_Cinematic_4K.mp4: title, the Movie Render Queue shots (3840x2160, 30 fps), the mutation
        card, two clips of the real-time run taken from gameplay_60.mkv (scaled up from 1920x1080, labelled), end card;
        0.8 s cross-fades; CC0 ambience plus a quiet CC0 music bed.
Both files: H.264 High, yuv420p, +faststart, no metadata (-map_metadata -1, and the muxer's own tags are switched off).
Every number on a card comes from the bench results (README "Benchmark results", Explanation/09 S5-S8) or, for the
mutation card, from the two committed campaign manifests it reads; none comes from the Showcase.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)     # python -I leaves the script's folder off the path
import measure_repeats  # noqa: E402  (same folder)
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
FONTS = os.path.join(ROOT, "Tools", "fonts")
VIDEO = os.path.join(ROOT, "Portfolio", "Video")
PARTS = os.path.join(VIDEO, "_parts")
RAW_CAPTURE = os.path.join(VIDEO, "_capture", "gameplay_raw.mkv")     # capture_gameplay.py: the frames with their desktop times
CAPTURE = os.path.join(VIDEO, "_capture", "gameplay_60.mkv")          # retime(): the same frames at a constant 60 fps
GAMEPLAY = os.path.join(VIDEO, "TestTrust_Gameplay_1080p60.mp4")
TRIM = 1.2             # seconds dropped from the start of the raw capture (Windows Graphics Capture starts with a stall)
GAMEPLAY_SECONDS = 58  # length of the gameplay video (the capture is 60 s; the end is spare)
HOLD_MS = 45.0         # a captured frame that stayed up this long is held for its real length (none is expected)
STALL_MS = 60.0        # a frame this long means the game or the capture stalled: record again
STAT_BOX = (1679, 240, 1846, 265)  # the "Game:" line of stat unit in the 1920x1080 window (read off gameplay_60.mkv at 14 s)
LIVE_LEFT = 1440       # the real-time captions start here (3840-wide units): right of the engine's frame-time graph
RENDERS = os.path.join(ROOT, "TestTrust", "Saved", "MovieRenders")
AUDIO = os.path.join(ROOT, "TestTrust", "ArtSource", "url")
AMBIENCE = os.path.join(AUDIO, "park_ambience_birds", "park_ambience_birds.wav")
MUSIC = os.path.join(AUDIO, "calm_piano_vaporware", "003_Vaporware_2.mp3")
MANIFESTS = (("Before", "its own 8 tests", os.path.join(ROOT, "Benchmarks", "Raw", "2026-11-21_025734_mut-updatebudget_manifest.json")),
             ("After", "8 tests + 3 written from the survivors", os.path.join(ROOT, "Benchmarks", "Raw", "2026-11-21_031329_mut-updatebudget_manifest.json")))
REVIEW = os.path.join(ROOT, "Tools", "mutation", "updatebudget_review.json")
ACCENT = (255, 196, 64)
FADE = 0.8
ENCODE_TAIL = ["-map_metadata", "-1", "-fflags", "+bitexact", "-movflags", "+faststart"]
# The label of each injected step in the gameplay video: (kicker, title). Every rate is the bench's (09 S5, 32 runs each).
STEP_LABELS = {
    0.0: ("No injected cost  \u00b7  the baseline", "The workload as it is."),
    0.25: ("Injected regression  \u00b7  +0.25 ms on the game thread", "Bench gate: caught in 56% / 41% of single runs."),
    0.5: ("Injected regression  \u00b7  +0.5 ms on the game thread", "Bench gate: caught in 94% / 88% of single runs."),
    1.0: ("Injected regression  \u00b7  +1.0 ms on the game thread", "Bench gate: caught in 32 of 32 single runs."),
}
# The cinematic, in order: ("card", file, seconds) | ("shot", name, seconds used, caption or None)
#   | ("live", injected ms, lead, seconds, caption): a real-time clip starting `lead` seconds before that step begins.
# 72.5 s of parts minus 11 cross-fades of 0.8 s = 63.7 s: inside the brief's 60-68 s.
CUT = [("card", "title.png", 4.0),
       ("shot", "S1_approach", 6.5, None),
       ("shot", "S2_enter_high", 7.0, "cap_workload_4k.png"),
       ("shot", "S3_duck_track", 6.0, None),
       ("card", "mutation.png", 6.0),
       ("shot", "S4_bench", 6.0, "cap_survivors_4k.png"),
       ("live", 1.0, 2.5, 6.0, "cap_live10_4k.png"),
       ("live", 0.25, 2.5, 6.0, "cap_live025_4k.png"),
       ("shot", "S5_shelves", 5.0, None),
       ("shot", "S6_crane", 7.0, "cap_honest_4k.png"),
       ("shot", "S7_pullback", 7.0, None),
       ("card", "end.png", 6.0)]


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def tracked(d, xy, text, f, fill, tr):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + tr


def card(path, lines, w=3840, h=2160):
    """lines: (kind, text) drawn top to bottom, left-aligned at a fixed margin, vertically centred as a block."""
    s = w / 3840
    img = Image.new("RGB", (w, h), (8, 7, 9))
    d = ImageDraw.Draw(img)
    styles = {"kicker": (font("Inter-SemiBold.ttf", int(36 * s)), ACCENT, 8, 90),
              "title": (font("InterDisplay-Light.ttf", int(210 * s)), (255, 255, 255), 0, 290),
              "sub": (font("Inter-Regular.ttf", int(58 * s)), (255, 255, 255, 215), 0, 96),
              "fact": (font("InterDisplay-Light.ttf", int(64 * s)), (235, 235, 235), 0, 92),
              "note": (font("Inter-Regular.ttf", int(36 * s)), (170, 170, 170), 0, 60),
              "gap": (None, None, 0, 60),
              "author": (font("Inter-Medium.ttf", int(32 * s)), (190, 190, 190), 7, 60)}
    total = sum(int(styles[k][3] * s) for k, _ in lines)
    x, y = int(300 * s), (h - total) // 2
    for kind, text in lines:
        f, fill, tr, step = styles[kind]
        if f is not None:
            if kind == "kicker":
                d.rectangle([x, y - int(40 * s), x + int(120 * s), y - int(36 * s)], fill=ACCENT)
            if tr:
                tracked(d, (x, y), text.upper(), f, fill, int(tr * s))
            else:
                d.text((x, y), text, font=f, fill=fill)
        y += int(step * s)
    img.save(path)


def caption(path, kicker, title, note, w=3840, h=2160, stat=None, dark=False, left=190):
    """Transparent overlay: a caption at the bottom over a soft gradient, starting `left` (in 3840-wide units) from the left
    edge. stat (1080p overlays only): a small tag and a hairline box round the "Game:" line of stat unit, so the viewer
    knows which number to watch. dark: a stronger gradient, for the real-time clips (their own debug text is bright).
    With left > 190 the gradient also fades out towards the left, so the engine's frame-time graph in the bottom-left
    corner of the real-time picture stays as bright as the game drew it."""
    s = w / 3840
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    grad = Image.new("L", (1, h), 0)
    for y in range(int(h * 0.62), h):
        t = max(0.0, (y - h * 0.62) / (h * 0.38))
        grad.putpixel((0, y), int((235 if dark else 185) * t ** (1.1 if dark else 1.5)))
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    alpha = np.asarray(grad.resize((w, h)), dtype=np.float32)
    if left > 190:
        columns = np.arange(w, dtype=np.float32)
        alpha *= np.clip((columns - (left - 120) * s) / (100 * s), 0.0, 1.0)[None, :]
    shade.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    x, y = int(left * s), h - int(430 * s)
    d.rectangle([x, y, x + int(120 * s), y + int(4 * s)], fill=ACCENT + (255,))
    tracked(d, (x, y + int(48 * s)), kicker.upper(), font("Inter-SemiBold.ttf", int(34 * s)), (255, 255, 255, 220), int(7 * s))
    d.text((x, y + int(110 * s)), title, font=font("InterDisplay-Light.ttf", int(110 * s)), fill=(255, 255, 255, 255))
    d.text((x, y + int(260 * s)), note, font=font("Inter-Regular.ttf", int(36 * s)), fill=(255, 255, 255, 170))
    if stat and STAT_BOX:
        box = STAT_BOX
        d.rectangle(box, outline=ACCENT + (255,), width=2)
        f = font("Inter-SemiBold.ttf", 15)
        tw = sum(d.textlength(c, font=f) for c in stat.upper()) + 2 * (len(stat) - 1)
        d.rectangle([box[0] - 26 - tw, box[1], box[0] - 4, box[3]], fill=(0, 0, 0, 170))
        tracked(d, (box[0] - 15 - tw, box[1] + 4), stat.upper(), f, ACCENT + (255,), 2)
    img.save(path)


def mutation_card(path, w=3840, h=2160):
    """The two UE5-UpdateBudget campaigns side by side, one square per mutant in the order the runner made them: filled =
    caught by a test (killed, or the test run crashed: the runner counts both as killed), open red = survived, open grey =
    survived but reviewed as equivalent (no input can tell it from the original). Read from the committed manifests and
    the committed review file; the counts under each grid are counted here from the same data."""
    review = json.load(open(REVIEW, encoding="utf-8"))
    img = Image.new("RGB", (w, h), (8, 7, 9))
    d = ImageDraw.Draw(img)
    x0 = 300
    tracked(d, (x0, 330), "MUTATION TESTING  \u00b7  UE5-UPDATEBUDGET'S SCHEDULER  \u00b7  39 MUTANTS", font("Inter-SemiBold.ttf", 36), ACCENT, 8)
    d.rectangle([x0, 290, x0 + 120, 294], fill=ACCENT)
    d.text((x0, 410), "Do the tests notice a planted bug?", font=font("InterDisplay-Light.ttf", 130), fill=(255, 255, 255))
    cell, gap, cols = 100, 22, 13
    for k, (name, tests, path_m) in enumerate(MANIFESTS):
        mutants = json.load(open(path_m, encoding="utf-8"))["mutants"]
        gx = x0 + k * 1700
        gy = 820
        tracked(d, (gx, gy - 110), f"{name.upper()}  \u00b7  {tests.upper()}", font("Inter-SemiBold.ttf", 34), (230, 230, 230), 6)
        caught = survived = equivalent = 0
        for i, m in enumerate(mutants):
            cx, cy = gx + (i % cols) * (cell + gap), gy + (i // cols) * (cell + gap)
            box = [cx, cy, cx + cell, cy + cell]
            if m["fate"] in ("killed", "crash"):
                d.rectangle(box, fill=(236, 236, 236))
                caught += 1
            elif review.get(m["id"], {}).get("verdict") == "equivalent":
                d.rectangle(box, outline=(120, 120, 120), width=5)
                equivalent += 1
            else:
                d.rectangle(box, outline=(255, 92, 72), width=7)
                survived += 1
        score = 100.0 * caught / (caught + survived)
        d.text((gx, gy + 3 * (cell + gap) + 40), f"{caught} of {caught + survived} caught  \u00b7  {score:.1f}%",
               font=font("InterDisplay-Light.ttf", 84), fill=(255, 255, 255))
        d.text((gx, gy + 3 * (cell + gap) + 150),
               f"{survived} survived" + (f"  \u00b7  {equivalent} equivalent, left out of the score" if equivalent else ""),
               font=font("Inter-Regular.ttf", 38), fill=(190, 190, 190))
    lx, ly = x0, 1800
    f = font("Inter-Regular.ttf", 34)
    d.rectangle([lx, ly, lx + 40, ly + 40], fill=(236, 236, 236))
    d.text((lx + 60, ly - 2), "caught (killed, or the test run crashed)", font=f, fill=(190, 190, 190))
    lx += 760
    d.rectangle([lx, ly, lx + 40, ly + 40], outline=(255, 92, 72), width=5)
    d.text((lx + 60, ly - 2), "survived: no test noticed", font=f, fill=(190, 190, 190))
    lx += 560
    d.rectangle([lx, ly, lx + 40, ly + 40], outline=(120, 120, 120), width=4)
    d.text((lx + 60, ly - 2), "equivalent: behaves exactly like the original", font=f, fill=(190, 190, 190))
    d.text((x0, 1900), "Campaigns of 2026-11-21 (Explanation/09 S6, S7), tests run headless in the editor. The three new tests went into a snapshot only.",
           font=font("Inter-Regular.ttf", 32), fill=(150, 150, 150))
    img.save(path)


def cards():
    os.makedirs(PARTS, exist_ok=True)
    card(os.path.join(PARTS, "title.png"), [
        ("kicker", "Project 03  \u00b7  Unreal Engine 5.8  \u00b7  C++ and Python"), ("title", "TestTrust"),
        ("sub", "Measuring whether tests catch bugs, and gating frame time"), ("gap", ""), ("author", "Krish Gangani")])
    mutation_card(os.path.join(PARTS, "mutation.png"))
    card(os.path.join(PARTS, "end.png"), [
        ("kicker", "Measured on the bench"), ("title", "TestTrust"),
        ("fact", "Mutation score of UE5-UpdateBudget's scheduler: 92.1% \u2192 100% with three survivor tests"),
        ("fact", "Gate, one run per decision: caught 100% at +1.0 ms, 88\u201394% at +0.5 ms, 41\u201356% at +0.25 ms"),
        ("fact", "False positives on 32 unchanged runs: 3.1% stored baseline, 15.6% interleaved"),
        ("note", "Packaged Development builds, bench batches. The test-shed scene is for show; it is not a benchmark."),
        ("note", "Art: Poly Haven (CC0)  \u00b7  Music: The Cynic Project (CC0)  \u00b7  Ambience: Thimras (CC0)"),
        ("gap", ""), ("author", "Krish Gangani")])
    caption(os.path.join(PARTS, "cap_workload_4k.png"), "The workload  \u00b7  the bench's gameplay, dressed as ducks",
            "Agents that sense, decide and act every frame.",
            "Movie render. The bench runs 1,000 of them in a packaged build; this hall shows 28.")
    caption(os.path.join(PARTS, "cap_survivors_4k.png"), "Mutation testing  \u00b7  the survivors",
            "Three survivors, three real gaps, three new tests.",
            "Movie render. A survivor is a planted bug no test noticed. Median cost: 13.9 s per mutant over 106 mutants.")
    live4k = "Real-time capture, scaled from 1080p. On-screen timings are illustrative."
    caption(os.path.join(PARTS, "cap_live10_4k.png"), "Real time  \u00b7  the probe injects +1.0 ms",
            "Watch Game in stat unit, top right.", live4k + " Bench gate: caught in 32 of 32 single runs.", dark=True, left=LIVE_LEFT)
    caption(os.path.join(PARTS, "cap_live025_4k.png"), "Real time  \u00b7  the probe injects +0.25 ms",
            "A quarter millisecond hides in the noise.", live4k + " Bench gate: caught in 56% / 41% of single runs.",
            dark=True, left=LIVE_LEFT)
    caption(os.path.join(PARTS, "cap_honest_4k.png"), "Honest result  \u00b7  targets fixed before the code",
            "Met: SC1\u2013SC4, SC8. Partly or not met: SC5\u2013SC7.",
            "Movie render. False positives meet the 5% target only against the stored baseline. Gate v2 is built but not yet measured.")
    note = "Real-time capture of the packaged build. On-screen timings are illustrative; the rates are the bench gate's (interleaved / stored)."
    for ms, (kicker, title) in STEP_LABELS.items():
        caption(os.path.join(PARTS, f"cap_step_{int(ms * 100):03d}_1080.png"), kicker, title, note, 1920, 1080,
                stat="watch the game thread", dark=True, left=LIVE_LEFT)
    print("cards written to", PARTS)


def step_intervals(meta):
    """[(start, end, injected ms)] on the time line of meta["events"] (seconds): each step from its logged start to the
    next one's; the video starts inside the step that was running when the recording began."""
    key = "seconds" if "frames" in meta else "capture_seconds"
    # Sorted by time only (a stable sort): the steps logged before the recording all map to 0.0 and must stay in log order.
    events = sorted(((e[key], e["injected_ms"]) for e in meta["events"] if e[key] is not None), key=lambda e: e[0])
    before = [ms for t, ms in events if t <= 0.0]
    starts = [(0.0, before[-1] if before else events[0][1])] + [(t, ms) for t, ms in events if t > 0.0]
    end = meta["seconds"] if "frames" in meta else 1e9
    return [(t, starts[i + 1][0] if i + 1 < len(starts) else end, ms) for i, (t, ms) in enumerate(starts)]


def retime():
    """gameplay_raw.mkv holds every frame the game presented, once, stamped with the time it reached the desktop. The desktop
    is composed at the display's refresh rate, so a frame of the 60 fps game stays up for a whole number of refreshes,
    16.7 ms on average. Sampling that at a fixed 60 Hz clock (ffmpeg's fps filter) repeats one frame and drops another
    every time two of them land in the same 16.7 ms slot, although the game made 60 frames every second. So the frames
    are kept in order, one per 1/60 s: each rendered frame is shown for the game's own time step (t.MaxFPS 60). Nothing
    is interpolated or dropped. A frame that stayed up for HOLD_MS or more would be held for its real length (the json
    lists any); one of STALL_MS or more stops the script (record again).
    The json also keeps the pacing numbers and the step times on the new time line (the game log's times, moved onto the
    capture's clock by the capture start time)."""
    raw_meta = json.load(open(os.path.splitext(RAW_CAPTURE)[0] + ".json", encoding="utf-8"))
    pts = sorted(float(x) for x in subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", RAW_CAPTURE],
        capture_output=True, text=True, check=True).stdout.split())
    diffs, _ = measure_repeats.frame_differences(RAW_CAPTURE)
    if len(diffs) + 1 != len(pts):
        sys.exit(f"{len(pts)} packets but {len(diffs) + 1} decoded frames")
    start_pts = pts[0]
    pts = np.array(pts) - start_pts
    new = np.concatenate([[True], diffs >= 0.1])
    keep = np.flatnonzero(new & (pts >= TRIM))
    gaps = np.diff(pts[keep]) * 1000.0                          # how long each kept frame stayed up
    hold = np.where(gaps >= HOLD_MS, np.rint(gaps * 60.0 / 1000.0).astype(int), 1)
    first_out = np.concatenate([[0], np.cumsum(hold)])          # the output frame each kept frame starts at
    wanted = GAMEPLAY_SECONDS * 60
    if first_out[-1] < wanted:
        sys.exit(f"only {first_out[-1]} output frames after the first {TRIM} s; {wanted} needed")
    used = int(np.searchsorted(first_out, wanted, side="left"))  # kept frames that are written
    keep, gaps, hold = keep[:used], gaps[:used], hold[:used]
    hold[-1] = wanted - first_out[used - 1]
    t0 = pts[keep[0]]

    def out_seconds(capture_seconds):
        """A moment of the capture on the new time line: the first written frame shown at or after it."""
        return round(float(first_out[min(used - 1, int((pts[keep] < capture_seconds).sum()))]) / 60.0, 3)

    events = [dict(e, seconds=out_seconds(e["capture_seconds"]) if pts[keep[0]] <= e["capture_seconds"] <= pts[keep[-1]]
                   else (0.0 if e["capture_seconds"] < pts[keep[0]] else None)) for e in raw_meta["events"]]
    meta = {"frames": wanted, "seconds": wanted / 60.0, "events": events}
    held = [{"seconds": round(float(first_out[i]) / 60.0, 3), "ms": round(float(gaps[i]), 1), "frames_held": int(hold[i])}
            for i in np.flatnonzero(gaps >= HOLD_MS)]
    stalls = [h for h in held if h["ms"] >= STALL_MS]
    normal = gaps[gaps < HOLD_MS]
    refresh_ms = 1000.0 / raw_meta["capture_hz"]
    refreshes = np.rint(normal / refresh_ms).astype(int)
    real = float(pts[keep[-1]] - t0)
    per_second = [int(((pts[keep] >= t0 + k) & (pts[keep] < t0 + k + 1)).sum()) for k in range(int(real))]
    meta.update({"source": os.path.basename(RAW_CAPTURE), "capture_hz": raw_meta["capture_hz"],
                 "captured_frames": int(len(pts)), "repeated_frames_skipped": int((~new[keep[0]:keep[-1] + 1]).sum()),
                 "trim_seconds": TRIM, "game_frames_written": used, "real_seconds": round(real + 1 / 60.0, 3),
                 "game_frames_per_real_second_min_max": [min(per_second), max(per_second)],
                 "refreshes_on_screen": {str(int(k)): int((refreshes == k).sum()) for k in np.unique(refreshes)},
                 "normal_gap_ms_mean_p99_max": [round(float(normal.mean()), 2), round(float(np.percentile(normal, 99)), 2),
                                                round(float(normal.max()), 2)],
                 "held_frames": held,
                 "steps": [{"start": a, "end": b, "injected_ms": ms} for a, b, ms in step_intervals(dict(meta))]})
    print(json.dumps(meta, indent=1), flush=True)
    if stalls:
        sys.exit(f"stalled frames: {stalls}: record again")

    size = 1920 * 1080 * 3 // 2              # one yuv420p frame
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", RAW_CAPTURE, "-an", "-fps_mode", "passthrough", "-pix_fmt", "yuv420p",
                            "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1920x1080",
                            "-framerate", "60", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "10",
                            "-pix_fmt", "yuv420p", "-map_metadata", "-1", CAPTURE], stdin=subprocess.PIPE)
    times = {int(k): int(n) for k, n in zip(keep, hold)}
    index = 0
    while True:
        frame = dec.stdout.read(size)
        if len(frame) < size:
            break
        for _ in range(times.get(index, 0)):
            enc.stdin.write(frame)
        index += 1
    enc.stdin.close()
    if dec.wait() != 0 or enc.wait() != 0:
        sys.exit("ffmpeg failed")
    json.dump(meta, open(os.path.splitext(CAPTURE)[0] + ".json", "w", encoding="utf-8"), indent=1)
    print("wrote", CAPTURE, flush=True)


def run(cmd):
    print(" ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def capture_meta():
    return json.load(open(os.path.splitext(CAPTURE)[0] + ".json", encoding="utf-8"))


def repeats(path):
    """Repeated frames of the finished file (the first and last second are left out: the fades). It must keep the
    smoothness rule: under 2 % and no run of 3."""
    diffs, fps = measure_repeats.frame_differences(path)
    repeat = diffs < 0.1
    part = repeat[int(fps):len(repeat) - int(fps)]
    longest = run_length = 0
    for r in part:
        run_length = run_length + 1 if r else 0
        longest = max(longest, run_length)
    out = {"video": os.path.basename(path), "threshold": 0.1, "frames": int(len(part)), "repeated_frames": int(part.sum()),
           "repeated_percent": round(100.0 * float(part.sum()) / max(1, len(part)), 3), "longest_run": longest}
    out["pass"] = out["repeated_percent"] < 2.0 and longest < 3
    return out


def gameplay():
    meta = capture_meta()
    intervals = [(m["start"], m["end"], m["injected_ms"]) for m in meta["steps"]]
    total = meta["seconds"]
    inputs, chain, prev = ["-i", CAPTURE], ["[0:v]setsar=1[b0]"], "b0"
    for k, ms in enumerate(sorted(STEP_LABELS)):
        inputs.extend(["-loop", "1", "-framerate", "60", "-i", os.path.join(PARTS, f"cap_step_{int(ms * 100):03d}_1080.png")])
        enable = "+".join(f"between(t,{a:.3f},{b - 1 / 120:.3f})" for a, b, m in intervals if m == ms) or "0"
        chain.append(f"[{k + 1}:v]format=rgba[o{k}];[{prev}][o{k}]overlay=0:0:enable='{enable}'[b{k + 1}]")
        prev = f"b{k + 1}"
    chain.append(f"[{prev}]fade=t=in:d=0.5,fade=t=out:st={total - 1:.3f}:d=1,format=yuv420p[vout]")
    chain.append(f"[{len(STEP_LABELS) + 1}:a]atrim=0:{total:.3f},volume=0.7,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3[aout]")
    run(["ffmpeg", "-hide_banner", "-y", *inputs, "-ss", "30", "-i", AMBIENCE, "-filter_complex", ";".join(chain),
         "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "60",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", *ENCODE_TAIL, GAMEPLAY])
    result = repeats(GAMEPLAY)
    print(json.dumps(result, indent=1), flush=True)
    json.dump(result, open(os.path.join(VIDEO, "_capture", "gameplay_repeats.json"), "w", encoding="utf-8"), indent=1)
    if not result["pass"]:
        sys.exit("the gameplay video fails the smoothness rule")


def cinematic():
    meta = capture_meta()
    norm = "fps=30,scale=3840:2160:flags=lanczos,format=yuv420p,setsar=1,settb=AVTB"
    inputs, chains, durations, labels = [], [], [], []
    idx = 0

    def overlay_input(name, seconds):
        inputs.extend(["-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", os.path.join(PARTS, name)])

    for k, item in enumerate(CUT):
        kind, seconds = item[0], item[2] if item[0] != "live" else item[3]
        if kind == "card":
            inputs.extend(["-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", os.path.join(PARTS, item[1])])
            cap = None
        elif kind == "shot":
            d = os.path.join(RENDERS, "SEQ_" + item[1])
            pngs = sorted(f for f in os.listdir(d) if f.endswith(".png"))
            # Movie Render Queue names the frames of a sequence with one camera cut "no shot.NNNN.png".
            stem = pngs[0].rsplit(".", 2)[0]
            if len(pngs) < seconds * 30:
                sys.exit(f"SEQ_{item[1]}: {len(pngs)} frames, {seconds * 30:.0f} needed")
            inputs.extend(["-framerate", "30", "-start_number", "0", "-t", str(seconds), "-i", os.path.join(d, stem + ".%04d.png")])
            cap = item[3]
        else:
            # The first recorded start of that step, at least `lead` seconds into the video.
            t = next(m["start"] for m in meta["steps"] if m["injected_ms"] == item[1] and m["start"] >= item[2])
            inputs.extend(["-ss", f"{t - item[2]:.3f}", "-t", str(seconds), "-i", CAPTURE])
            cap = item[4]
        if cap:
            overlay_input(cap, seconds)
            chains.append(f"[{idx}:v]{norm}[c{k}];[{idx + 1}:v]format=rgba,scale=3840:2160,fade=t=in:st=0.6:d=0.6:alpha=1,"
                          f"fade=t=out:st={seconds - 1.2:.2f}:d=0.6:alpha=1[o{k}];"
                          f"[c{k}][o{k}]overlay=0:0:format=auto,format=yuv420p,settb=AVTB[v{k}]")
            idx += 2
        else:
            chains.append(f"[{idx}:v]{norm}[v{k}]")
            idx += 1
        durations.append(seconds)
        labels.append(f"v{k}")
    prev, offset = labels[0], 0.0
    for k in range(1, len(labels)):
        offset += durations[k - 1] - FADE
        out = f"x{k}"
        chains.append(f"[{prev}][{labels[k]}]xfade=transition=fade:duration={FADE}:offset={offset:.3f}[{out}]")
        prev = out
    total = sum(durations) - FADE * (len(durations) - 1)
    chains.append(f"[{prev}]fade=t=in:d=1.0,fade=t=out:st={total - 1.5:.3f}:d=1.5[vout]")
    a, m = idx, idx + 1
    inputs.extend(["-ss", "60", "-i", AMBIENCE, "-i", MUSIC])
    chains.append(f"[{a}:a]atrim=0:{total:.3f},volume=0.55,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3[amb];"
                  f"[{m}:a]atrim=0:{total:.3f},volume=0.35,afade=t=in:d=3,afade=t=out:st={total - 4:.3f}:d=4[mus];"
                  f"[amb][mus]amix=inputs=2:normalize=0,alimiter=limit=0.9[aout]")
    out = os.path.join(VIDEO, "TestTrust_Cinematic_4K.mp4")
    print(f"cinematic: {total:.2f} s", flush=True)
    run(["ffmpeg", "-hide_banner", "-y", *inputs, "-filter_complex", ";".join(chains), "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30",
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{total:.3f}", *ENCODE_TAIL, out])


if __name__ == "__main__":
    {"cards": cards, "retime": retime, "gameplay": gameplay, "cinematic": cinematic}.get(sys.argv[1] if len(sys.argv) > 1 else "",
                                                                             lambda: sys.exit(__doc__))()
