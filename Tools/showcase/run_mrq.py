"""Render one Showcase Level Sequence with Movie Render Queue from the command line (media only; run it through the queue).

    python -I -u Tools/showcase/run_mrq.py SEQ_Stills_Floor CFG_StillPreview [director options] [-- extra engine args]

The editor binary runs the map in -game mode and Movie Render Queue renders the sequence with the preset, then quits
(-LevelSequence= / -MoviePipelineConfig=: MovieRenderPipelineCommandLine.cpp:148,153; usage example at :203-209).
The Showcase director's options go on the command line (TTShowcaseDirector.h). Mesh distance fields (needed by Lumen's
software tracing) are switched on for this process only; the project's own config, which the benchmark uses, keeps the
engine default (off).
"""
import argparse
import glob
import os
import subprocess
import sys

UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "TestTrust"))
UPROJECT = os.path.join(PROJECT_DIR, "TestTrust.uproject")
MAP = "/Game/Showcase/Maps/Showcase"
SHOWCASE_INI = "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=True"
# Movie Render Queue (and the sequence tools) for this process only (-EnablePlugins=, PluginManager.cpp:1546): the .uproject
# doesn't list them, because an enabled Movie Render Queue plugin makes every cook try to cook its editor-only widgets.
PLUGINS = "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline"


def director_args(args) -> list:
    """The command-line switches ATTShowcaseDirector reads, from this script's options."""
    out = []
    if args.agents >= 0:
        out.append(f"-TTShowcaseAgents={args.agents}")
    if args.steps:
        out.append(f"-TTShowcaseSteps={args.steps}")
    return out


def add_director_options(ap) -> None:
    ap.add_argument("--agents", type=int, default=-1, help="-TTShowcaseAgents (default: every centre of the map)")
    ap.add_argument("--steps", default="", help="-TTShowcaseSteps, e.g. 0,1 (default: the map's own: none)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sequence")
    ap.add_argument("config")
    add_director_options(ap)
    ap.add_argument("extra", nargs="*", help="extra engine arguments, passed through unchanged")
    args = ap.parse_args()

    out_dir = os.path.join(PROJECT_DIR, "Saved", "MovieRenders", args.sequence)
    for old in glob.glob(os.path.join(out_dir, "*.png")):
        os.remove(old)

    cmd = [UE, UPROJECT, MAP, "-game",
           f"-LevelSequence={'/Game/Showcase/Cinematics/' + args.sequence}.{args.sequence}",
           f"-MoviePipelineConfig={'/Game/Showcase/Cinematics/' + args.config}.{args.config}",
           "-windowed", "-resx=1280", "-resy=720", "-unattended", "-nosplash", "-nosound", "-log", "-stdout",
           SHOWCASE_INI, PLUGINS] + director_args(args) + args.extra
    print("RUN", " ".join(cmd), flush=True)
    code = subprocess.call(cmd)
    frames = sorted(glob.glob(os.path.join(out_dir, "*.png")))
    print(f"MRQ exit {code}; {len(frames)} frames in {out_dir}", flush=True)
    return code if code != 0 else (0 if frames else 3)


if __name__ == "__main__":
    sys.exit(main())
