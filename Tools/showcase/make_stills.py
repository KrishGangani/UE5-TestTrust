"""Collect the Showcase screenshots (media only; plain Python + Pillow + ffmpeg, no engine).

    python -I make_stills.py raw
        Movie Render Queue 4K stills (the SEQ_Stills_<group> sequences rendered with CFG_Still) ->
        Portfolio/Screenshots/Raw/<nn>_<name>.png (full 3840x2160, git-ignored) and
        Media/Screenshots/Raw/<nn>_<name>_web.jpg (1920 px, committed).
    python -I make_stills.py debug VIDEO SECONDS NAME [SECONDS NAME ...]
        Frames of the real-time capture of the packaged build (1920x1080, with stat unitgraph and the director's status
        line) -> the same two folders. Movie Render Queue cannot show them: see Explanation/08, "Showcase media pipeline".
    python -I make_stills.py compare VIDEO SECONDS_BEFORE SECONDS_AFTER
        Before/after card (two frames of the gameplay video side by side: no injected cost, then +1.0 ms) ->
        Annotated/09_before_after.
    python -I make_stills.py cover
        The 4:3 part of still 01 used for the upload kit's cover -> _wip/cover_source.png (input of fiverr_kit.json).
    python -I make_stills.py annotated
        Runs Tools/annotate.py on Tools/showcase/annotations.json (full PNGs to Portfolio/Screenshots/Annotated) and copies
        the 1920 px _web.jpg files to Media/Screenshots/Annotated; then the real-time frames' captions.
Every file is written fresh by Pillow, so no metadata from the renderer is carried over.
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
RENDERS = os.path.join(ROOT, "TestTrust", "Saved", "MovieRenders")
FULL = os.path.join(ROOT, "Portfolio", "Screenshots")
WEB = os.path.join(ROOT, "Media", "Screenshots")
FIRST_DEBUG = 13          # the real-time frames are numbered after the 12 rendered stills
# The first five lines of stat unit (Frame, Game, Draw, RHIT, GPU Time) in a 1920x1080 real-time frame, read off
# gameplay_60.mkv. Not the frame-time graph: at its 33.9 ms scale a 1 ms rise of the game-thread line is a few pixels.
STAT_CROP = (1630, 214, 1920, 334)
# Annotated real-time frames: (raw still, name, kicker, title, note). No number is added from the capture: the numbers in
# the picture are the game's own on-screen timings, which are illustrative; the rates in the notes are the bench's.
DEBUG_ANNOTATED = (
    ("13_debug_baseline", "06_debug_baseline_annotated", "Real time  \u00b7  no injected cost", "The workload's own frame.",
     "Packaged Showcase build: 28 agents sense, decide and act every frame. Timings are illustrative."),
    ("14_debug_inject_1ms", "07_debug_inject_annotated", "Real time  \u00b7  the probe injects +1.0 ms",
     "Game time in stat unit rises.",
     "The same run ten seconds later. Bench gate: caught in 32 of 32 single runs. Timings here are illustrative."))


def save_pair(img, kind, stem):
    os.makedirs(os.path.join(FULL, kind), exist_ok=True)
    os.makedirs(os.path.join(WEB, kind), exist_ok=True)
    img = img.convert("RGB")
    img.save(os.path.join(FULL, kind, stem + ".png"), optimize=True)
    web = img.resize((1920, round(img.height * 1920 / img.width)), Image.LANCZOS)
    web.save(os.path.join(WEB, kind, stem + "_web.jpg"), quality=90, subsampling=0)
    print(f"{kind}/{stem}: {img.width}x{img.height}")


def raw():
    data = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8"))
    for group in data["stills"]:
        folder = os.path.join(RENDERS, "SEQ_Stills_" + group["name"])
        for i, s in enumerate(group["cams"]):
            # Every still is a 2-frame camera cut; Movie Render Queue names the cuts "no shot(1)", "no shot(2)", ... and the
            # first frame of each cut is the one kept (the second is outside the camera's keyed range). The camera's name
            # carries its number: "P07_outside_in" -> 07_outside_in.
            src = os.path.join(folder, f"no shot({i + 1}).{2 * i:04d}.png")
            if os.path.exists(src):
                number, name = s["name"].split("_", 1)
                save_pair(Image.open(src), "Raw", f"{number[1:]}_{name}")


def grab(video, seconds):
    tmp = os.path.join(ROOT, "_wip", "frame.png")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    subprocess.check_call(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{float(seconds):.3f}", "-i", video,
                           "-frames:v", "1", tmp])
    return Image.open(tmp).convert("RGB")


def debug(video, pairs):
    for k in range(0, len(pairs), 2):
        save_pair(grab(video, pairs[k]), "Raw", f"{FIRST_DEBUG + k // 2:02d}_{pairs[k + 1]}")


def compare(video, t_before, t_after):
    """Before/after card from the gameplay capture: a frame with no injected cost beside one with +1.0 ms, each taken
    several seconds into its step so stat unit's averages have settled. Each side is the whole frame at a third of its
    size and, under it, the first lines of stat unit cut from the same frame (STAT_CROP) at twice their size. 1440x1080,
    so it also crops to 4:3 cleanly; the top-right corner stays empty for the upload kit's author mark. Nothing is drawn
    over the frames."""
    card = Image.new("RGB", (1440, 1080), (8, 7, 9))
    d = ImageDraw.Draw(card)
    fonts = os.path.join(ROOT, "Tools", "fonts")

    def tracked(x, y, text, f, fill, gap):
        for ch in text:
            d.text((x, y), ch, font=f, fill=fill)
            x += d.textlength(ch, font=f) + gap

    # Kept short: the upload kit draws its author mark in the top-right corner of this card.
    tracked(40, 44, "REAL-TIME CAPTURE  \u00b7  ONE RUN  \u00b7  ILLUSTRATIVE TIMINGS",
            ImageFont.truetype(os.path.join(fonts, "Inter-Medium.ttf"), 15), (170, 170, 170), 3)
    f = ImageFont.truetype(os.path.join(fonts, "Inter-SemiBold.ttf"), 22)
    small = ImageFont.truetype(os.path.join(fonts, "Inter-Regular.ttf"), 17)
    x0, y0, x1, y1 = STAT_CROP
    w = 640
    h = round((y1 - y0) * w / (x1 - x0))
    sides = ((t_before, "NO INJECTED COST", "The workload's own frame: Game is the baseline."),
             (t_after, "PROBE INJECTS +1.0 MS", "The same workload plus the probe's busy-wait: watch Game."))
    for k, (t, label, note) in enumerate(sides):
        x = 40 + 720 * k
        frame = grab(video, t)
        tracked(x, 110, label, f, (255, 196, 64), 4)
        card.paste(frame.resize((w, 360), Image.LANCZOS), (x, 160))
        card.paste(frame.crop(STAT_CROP).resize((w, h), Image.LANCZOS), (x, 560))
        d.text((x, 560 + h + 26), note, font=small, fill=(190, 190, 190))
    save_pair(card, "Annotated", "09_before_after")


def cover():
    """The upload kit's cover uses a 4:3 part of still 01 (2880x2160 of 3840x2160). The lower half is darkened towards the
    bottom edge (to 40 % brightness) so the title and the numbers read over the floor; the cover is a designed image, the
    raw still stays as rendered."""
    out = os.path.join(ROOT, "_wip", "cover_source.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img = np.asarray(Image.open(os.path.join(FULL, "Raw", "01_hall_wide.png")).convert("RGB").crop((480, 0, 3360, 2160)), dtype=np.float32)
    rows = np.linspace(0.0, 1.0, img.shape[0], dtype=np.float32)
    shade = 1.0 - 0.6 * np.clip((rows - 0.42) / 0.5, 0.0, 1.0) ** 1.3
    Image.fromarray(np.clip(img * shade[:, None, None], 0, 255).astype(np.uint8)).save(out)
    print("wrote", out)


def annotated():
    spec = os.path.join(HERE, "annotations.json")
    subprocess.check_call([sys.executable, "-I", os.path.join(ROOT, "Tools", "annotate.py"), spec])
    out = os.path.join(HERE, json.load(open(spec, encoding="utf-8"))["out_dir"])
    os.makedirs(os.path.join(WEB, "Annotated"), exist_ok=True)
    for f in os.listdir(out):
        if f.endswith("_web.jpg"):
            shutil.move(os.path.join(out, f), os.path.join(WEB, "Annotated", f))
            print("Annotated/" + f)
    debug_annotated()


def debug_annotated():
    """The real-time frames get the gameplay video's caption (make_videos.caption), not annotate.py's: that one sits
    bottom-left over a full-width gradient, which is where the engine draws its frame-time graph. This caption starts to
    the right of the graph and leaves it as bright as the game drew it."""
    sys.path.insert(0, HERE)
    import make_videos
    tmp = os.path.join(ROOT, "_wip", "overlay.png")
    mark_font = ImageFont.truetype(os.path.join(ROOT, "Tools", "fonts", "Inter-Medium.ttf"), 14)
    for source, name, kicker, title, note in DEBUG_ANNOTATED:
        make_videos.caption(tmp, kicker, title, note, 1920, 1080, dark=True, left=make_videos.LIVE_LEFT)
        img = Image.alpha_composite(Image.open(os.path.join(FULL, "Raw", source + ".png")).convert("RGBA"), Image.open(tmp))
        d = ImageDraw.Draw(img)
        mark = "KRISH GANGANI  \u00b7  UE5  \u00b7  TESTTRUST"
        x = 1920 - 95 - sum(d.textlength(ch, font=mark_font) + 3 for ch in mark)
        for ch in mark:
            d.text((x, 1050), ch, font=mark_font, fill=(255, 255, 255, 200))   # under the caption's note line
            x += d.textlength(ch, font=mark_font) + 3
        save_pair(img, "Annotated", name)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "raw":
        raw()
    elif cmd == "debug":
        debug(sys.argv[2], sys.argv[3:])
    elif cmd == "compare":
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "cover":
        cover()
    elif cmd == "annotated":
        annotated()
    else:
        sys.exit(__doc__)
