"""Automatic saving of activity reports to a folder the person chose (Settings > Activity). Off by default; nothing is written until it is switched on AND a folder is chosen.
Reports never contain API keys (the report builder masks them). Files are new each time (never overwritten) and the oldest are removed beyond the number to keep."""
import os
import re
import tempfile
import time
from pathlib import Path

from vibesimulation.workspaces.activity.export import pdf, report

PREFIX = "vibesimulation-report-"
WHEN = {"quit": "When I quit", "10": "Every 10 minutes", "60": "Every hour"}


class AutosaveError(Exception): pass


def enabled(cfg): return bool(cfg.get("report_auto", False)) and bool(str(cfg.get("report_dir", "")).strip())


def folder(cfg):
    """The chosen folder as an absolute Path, created if missing. Raises AutosaveError when it cannot be used (not a folder, not writable)."""
    raw = str(cfg.get("report_dir", "")).strip()
    if not raw: raise AutosaveError("No folder is chosen for the reports.")
    p = Path(os.path.expanduser(raw))
    if not p.is_absolute(): raise AutosaveError("The report folder must be a full path (for example C:\\Reports or /home/you/reports).")
    try: p.mkdir(parents=True, exist_ok=True)
    except OSError as e: raise AutosaveError(f"The report folder cannot be created: {e.strerror or e}")
    if not p.is_dir() or not os.access(p, os.W_OK): raise AutosaveError("The report folder is not writable.")
    return p


def _write(path, data):
    """Write through a temporary file in the same folder, then rename: a crash never leaves half a report."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-report-")
    try:
        with os.fdopen(fd, "wb") as fh: fh.write(data)
        os.replace(tmp, path)
    except OSError:
        try: os.unlink(tmp)
        except OSError: pass
        raise


def prune(directory, keep):
    """Keep only the newest `keep` reports made by this feature (0 or less: keep all). Other files in the folder are never touched."""
    if keep <= 0: return []
    mine = sorted((p for p in Path(directory).iterdir() if p.is_file() and re.fullmatch(re.escape(PREFIX) + r"\d{8}-\d{6}(?:-\d+)?\.(?:md|pdf)", p.name)), key=lambda p: p.stat().st_mtime)
    gone = []
    stamps = list(dict.fromkeys(re.sub(r"\.(?:md|pdf)$", "", p.name) for p in mine))            # a Markdown and a PDF of the same moment count as one report
    for s in stamps[:max(0, len(stamps) - keep)]:
        for p in mine:
            if p.name.startswith(s + "."):
                try: p.unlink(); gone.append(p)
                except OSError: pass
    return gone


def save_now(cfg, entries=None):
    """Write one report (Markdown, PDF or both, per Settings) and return the list of paths written."""
    d = folder(cfg); text = report.build(cfg, entries); stamp = time.strftime("%Y%m%d-%H%M%S"); fmt = cfg.get("report_format", "md"); out = []
    base = d / (PREFIX + stamp); n = 1
    while any(Path(str(base) + e).exists() for e in (".md", ".pdf")): n += 1; base = d / f"{PREFIX}{stamp}-{n}"
    if fmt in ("md", "both"): p = Path(str(base) + ".md"); _write(p, text.encode("utf-8")); out.append(p)
    if fmt in ("pdf", "both"): p = Path(str(base) + ".pdf"); _write(p, pdf.build(text)); out.append(p)
    try: keep = int(cfg.get("report_keep", 20))
    except (TypeError, ValueError): keep = 20
    prune(d, keep)
    return out
