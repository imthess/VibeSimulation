"""Hand a run to an external waveform viewer, when one is installed: GTKWave (or Surfer). Nothing is bundled and nothing is needed: without a viewer
the Waveform tab simply has no button for it."""
import os, shutil, subprocess, tempfile

VIEWERS = ("gtkwave", "surfer")


def find_viewer():
    """(name, path) of the first viewer found: VIBE_GTKWAVE=<path> or gtkwave / surfer on the PATH; None if there is none."""
    env = os.environ.get("VIBE_GTKWAVE")
    if env and os.path.isfile(env): return "gtkwave", env
    for name in VIEWERS:
        p = shutil.which(name)
        if p: return name, p
    return None


def open_in_viewer(vcd_text, viewer=None, launch=True):
    """Write the VCD text to a temporary file and start the viewer on it. -> (viewer name, file path). Raises OSError when there is no viewer."""
    viewer = viewer or find_viewer()
    if viewer is None: raise OSError("no waveform viewer (gtkwave or surfer) was found on this computer")
    d = tempfile.mkdtemp(prefix="vibesim_wave_"); path = os.path.join(d, "dump.vcd")
    with open(path, "w", encoding="utf-8") as f: f.write(vcd_text)
    if launch: subprocess.Popen([viewer[1], path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return viewer[0], path
