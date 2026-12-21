"""Real-time capture of the packaged Showcase build for the gameplay video (media only; run it through the queue).

    python -I -u Tools/showcase/capture_gameplay.py [--seconds 60] [--out FILE]
    python -I -u Tools/showcase/capture_gameplay.py --probe

Record (default):
  1. Starts Build_Showcase/Windows/TestTrust.exe on the live map (one slow camera pass along the hall) in a borderless
     1920x1080 window at the top-left of the display, capped at 60 frames per second (t.MaxFPS 60, no VSync). The Showcase
     director (TTShowcaseDirector.cpp) runs the workload agents every frame and injects the probe's busy-wait on the game
     thread in steps: --steps (default 0, 1, 0, 0.5, 0, 0.25 ms: each size of the gate batch S5 after a step without any
     injected cost, so every rise starts from the same baseline), --step-seconds each, in a loop from --first-step
     seconds of world time. It logs every step change with its time ("Showcase: inject ...").
     "stat unitgraph" (the engine's frame-time lines and graph; it switches "stat unit" on, UnrealEngine.cpp:19886-19893),
     "stat raw" (the graph plots each frame's own time instead of the smoothed one, UnrealClient.cpp:455-464) and the
     director's status line (-TTShowcaseHud) are switched on. Render settings are the Showcase's own plus --cvars.
  2. Waits until the director logs the second start of step 0 (the first loop is warm-up: shaders, Lumen and the window
     have settled by then) and records --seconds of the window with ffmpeg's gfxcapture source (Windows Graphics Capture:
     it follows the window, not the desktop). Every frame the game presents is written once, with the time it reached
     the desktop (-fps_mode passthrough; max_framerate = the display's refresh rate, so no frame is held back). No
     frame-rate conversion happens here: make_videos.py "retime" turns those frames into a 60 fps file. NVENC, CQ 14.
  3. Stops the game and writes <out>.json: the capture start time (UTC) and every step change of the game log in
     capture time.
Probe (--probe): no recording. The same run with the CSV profiler from the first frame (-csvCaptureFrames=,
  CsvProfiler.cpp:5177); the game exits when the capture is complete (-ExitAfterCsvProfiling, :4309). Prints the step
  changes and, per injected step, the frame, game-thread, render-thread and GPU time of the frames after the first loop.
  A frame's step is the director's own CSV column "TTShowcaseInjectedMs" (CSV_CUSTOM_STAT_GLOBAL in
  TTShowcaseDirector.cpp), written in the frame that spins, so no frame is assigned by guesswork. The frames before the
  second start of step 0 (the first loop) are warm-up and are left out.
Render cost (--cvars): console variables set for this process only, with device-profile priority (-dpcvars=,
  DeviceProfileManager.cpp:737-768), so they win over the scalability groups. Never written to a config file.
The headline numbers of this project come from the benchmark batches (Benchmarks/), never from this capture.
"""
import argparse
import ctypes
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import csv_stats  # noqa: E402  (Tools/csv_stats.py)

# Per-monitor-v2 DPI awareness for this script, so window rectangles are physical pixels.
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
GAME_DIR = os.path.join(ROOT, "Build_Showcase", "Windows")
EXE = os.path.join(GAME_DIR, "TestTrust.exe")
SAVED = os.path.join(GAME_DIR, "TestTrust", "Saved")
GAME_LOG = os.path.join(SAVED, "Logs", "TestTrust.log")
CSV_DIR = os.path.join(SAVED, "Profiling", "CSV")
MAP = "/Game/Showcase/Maps/Showcase_Live"
W, H = 1920, 1080
STEP = re.compile(r"^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\].*Showcase: inject ([\d.]+) ms \(step (-?\d+)\) at ([\d.]+) s")
TIMES = ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime")


def find_window(timeout_s):
    """The game's top-level window (class UnrealWindow) once its client area covers W x H at the top-left of the screen
    and has kept the same size for three polls in a row; returns (hwnd, client rect in screen pixels)."""
    user32 = ctypes.windll.user32
    end = time.time() + timeout_s
    hwnd, client, same = None, None, 0
    while time.time() < end:
        hwnd = user32.FindWindowW("UnrealWindow", None)
        if hwnd:
            rect = (ctypes.c_long * 4)()
            user32.GetClientRect(hwnd, rect)
            pt = (ctypes.c_long * 2)(0, 0)
            user32.ClientToScreen(hwnd, pt)
            now = (pt[0], pt[1], rect[2], rect[3])
            same = same + 1 if now == client else 0
            client = now
            if same >= 2 and client[:2] == (0, 0) and client[2] >= W and client[3] >= H:
                break
        time.sleep(0.5)
    return hwnd, client


def display_refresh_hz():
    """The primary display's refresh rate (GetDeviceCaps VREFRESH = 116)."""
    hdc = ctypes.windll.user32.GetDC(0)
    hz = ctypes.windll.gdi32.GetDeviceCaps(hdc, 116)
    ctypes.windll.user32.ReleaseDC(0, hdc)
    return hz if hz > 1 else 60


def logged_steps():
    """Every step change the director has logged so far: [{"ms", "step", "world_seconds", "utc"}] in log order."""
    out = []
    if os.path.exists(GAME_LOG):
        for line in open(GAME_LOG, encoding="utf-8", errors="replace"):
            m = STEP.match(line.rstrip())
            if m:
                y, mo, d, h, mi, s, ms = (int(g) for g in m.groups()[:7])
                out.append({"ms": float(m.group(8)), "step": int(m.group(9)), "world_seconds": float(m.group(10)),
                            "utc": dt.datetime(y, mo, d, h, mi, s, ms * 1000, tzinfo=dt.timezone.utc)})
    return out


def game_command(args, csv_frames):
    # A packaged game is not DPI aware by default ([/Script/Engine.UserInterfaceSettings] bAllowHighDPIInGameMode=False,
    # BaseEngine.ini, read by FSlateApplication::InitHighDPI), so on this 150 % display Windows would stretch the back
    # buffer. Turning it on for this run makes -ResX/-ResY physical pixels; -ForceRes stops the engine shrinking the window
    # to fit the work area (GameEngine.cpp:413-414). -FORCELOGFLUSH (OutputDeviceFile.cpp:575) writes every log line at
    # once, so this script sees a step when it happens. -novsync: UnrealEngine.cpp:2559.
    return [EXE, MAP, "-windowed", f"-ResX={W}", f"-ResY={H}", "-ForceRes", "-WinX=0", "-WinY=0",
            "-ini:Engine:[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True",
            "-ini:Game:[/Script/EngineSettings.GeneralProjectSettings]:bUseBorderlessWindow=True",
            "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True",
            f"-TTShowcaseSteps={args.steps}", f"-TTShowcaseStepSeconds={args.step_seconds}",
            f"-TTShowcaseFirstStep={args.first_step}", "-TTShowcaseHud",
            f"-ExecCmds=stat unitgraph,stat raw,t.MaxFPS {args.max_fps}",
            "-novsync", "-FORCELOGFLUSH", "-nosound", "-nosplash", "-log"] + \
        ([f"-dpcvars={args.cvars}"] if args.cvars else []) + ([f"-csvCaptureFrames={csv_frames}"] if csv_frames else [])


def kill(game):
    subprocess.call(["taskkill", "/T", "/F", "/PID", str(game.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def probe(args):
    before = set(glob.glob(os.path.join(CSV_DIR, "*.csv")))
    cmd = game_command(args, args.probe_frames) + ["-ExitAfterCsvProfiling"]
    print("GAME", " ".join(cmd), flush=True)
    game = subprocess.Popen(cmd)
    try:
        game.wait(timeout=600)
    except subprocess.TimeoutExpired:
        kill(game)
        print("probe: the game did not exit by itself", flush=True)
        return 3
    for e in logged_steps():
        print("STEP", e["utc"].strftime("%H:%M:%S.%f")[:-3], f"{e['ms']:.2f} ms", e["step"], f"world {e['world_seconds']:.2f} s", flush=True)
    new = sorted(set(glob.glob(os.path.join(CSV_DIR, "*.csv"))) - before, key=os.path.getmtime)
    if not new:
        print("probe: no CSV written", flush=True)
        return 3
    header, rows, _, _ = csv_stats.load_capture(new[-1])
    col = {name: header.index(name) for name in TIMES}
    inj = header.index("TTShowcaseInjectedMs")
    loop = len(args.steps.split(","))
    per_step, t, slow, changes, last = {}, 0.0, [], 0, None
    for row in rows:
        try:
            f = {k: float(row[i]) for k, i in col.items()}
            ms = round(float(row[inj]), 2)
        except (ValueError, IndexError):
            continue                          # a frame before the director's first tick
        t += f["FrameTime"] / 1000.0
        if last is not None and ms != last:
            changes += 1
        last = ms
        if changes < loop:                    # the first loop of steps is warm-up
            continue
        per_step.setdefault(ms, []).append(f)
        if f["FrameTime"] > 25.0:
            slow.append((round(t, 2), ms, round(f["FrameTime"], 1)))
    for ms, kept in sorted(per_step.items()):
        out = {"injected_ms": ms, "frames": len(kept), "frames_over_25_ms": sum(1 for f in kept if f["FrameTime"] > 25.0)}
        for k in TIMES:
            st = csv_stats.summarize([f[k] for f in kept])
            out[k] = {"median": round(st["median"], 2), "p99": round(st["p99"], 2), "max": round(st["max"], 2)}
        print("PROBE", json.dumps(out), flush=True)
    for item in slow:
        print("SLOW (s since the first profiled frame, injected ms, frame ms)", item, flush=True)
    return 0


def record(args):
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    cmd = game_command(args, 0)
    print("GAME", " ".join(cmd), flush=True)
    game = subprocess.Popen(cmd)
    try:
        hwnd, client = find_window(90)
        if not hwnd:
            print("no game window", flush=True)
            return 2
        print(f"window {hwnd:#x}, client area (x, y, w, h) = {client}", flush=True)
        if not (client[:2] == (0, 0) and client[2] >= W and client[3] >= H):
            print(f"client area does not cover {W}x{H} at 0,0; refusing to record a scaled or clipped capture", flush=True)
            return 4
        # Warm-up is the first loop of steps: the recording starts when step 0 begins for the second time.
        steps = args.steps.split(",")
        end = time.time() + args.first_step + len(steps) * args.step_seconds + 120.0
        while sum(1 for e in logged_steps() if e["step"] == 0) < 2:
            if time.time() > end:
                print("the game never started the second loop of steps", flush=True)
                return 5
            time.sleep(0.05)

        hz = display_refresh_hz()
        ff = ["ffmpeg", "-hide_banner", "-y", "-f", "lavfi",
              "-i", f"gfxcapture=hwnd={hwnd}:capture_cursor=0:max_framerate={hz}"
                    f":crop_right={client[2] - W}:crop_bottom={client[3] - H},hwdownload,format=bgra",
              "-t", str(args.seconds), "-fps_mode", "passthrough", "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq",
              "-rc", "vbr", "-cq", "14", "-b:v", "0", "-pix_fmt", "yuv420p", "-map_metadata", "-1", args.out]
        print("FFMPEG", " ".join(ff), flush=True)
        start_utc = dt.datetime.now(dt.timezone.utc)
        code = subprocess.call(ff)
    finally:
        kill(game)

    time.sleep(1.0)
    events = [{"injected_ms": e["ms"], "step": e["step"], "world_seconds": e["world_seconds"],
               "capture_seconds": round((e["utc"] - start_utc).total_seconds(), 3)} for e in logged_steps()]
    meta = {"capture_start_utc": start_utc.isoformat(), "seconds": args.seconds, "steps": args.steps,
            "step_seconds": args.step_seconds, "first_step": args.first_step, "max_fps": args.max_fps, "cvars": args.cvars,
            "capture_hz": hz, "events": events, "ffmpeg_exit": code}
    json.dump(meta, open(os.path.splitext(args.out)[0] + ".json", "w", encoding="utf-8"), indent=1)
    print("META", json.dumps(meta), flush=True)
    return code


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--steps", default="0,1,0,0.5,0,0.25", help="-TTShowcaseSteps: injected game-thread ms per step, in a loop")
    ap.add_argument("--step-seconds", type=float, default=10.0, help="-TTShowcaseStepSeconds")
    ap.add_argument("--first-step", type=float, default=6.0, help="-TTShowcaseFirstStep: world seconds of the first step")
    ap.add_argument("--max-fps", type=int, default=60, help="t.MaxFPS (UnrealEngine.cpp:12137); 0 = uncapped")
    ap.add_argument("--cvars", default="", help="-dpcvars= for this process only, e.g. r.Shadow.Virtual.Enable=1")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--probe-frames", type=int, default=7800)
    ap.add_argument("--out", default=os.path.join(ROOT, "Portfolio", "Video", "_capture", "gameplay_raw.mkv"))
    args = ap.parse_args()
    if os.path.exists(GAME_LOG):
        os.remove(GAME_LOG)
    return probe(args) if args.probe else record(args)


if __name__ == "__main__":
    sys.exit(main())
