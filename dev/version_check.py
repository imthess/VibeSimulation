"""The version number must be the same everywhere a release states it: pyproject.toml, __version__, the README, the top of the CHANGELOG,
the release notes file and the GUI test that checks it."""
import os, re, sys
root = os.path.join(os.path.dirname(__file__), "..")
def read(p): return open(os.path.join(root, p), encoding="utf-8").read()
v = re.search(r'^version = "([^"]+)"', read("pyproject.toml"), re.M).group(1)
checks = {
    "src/vibesimulation/__init__.py": f'__version__ = "{v}"' in read("src/vibesimulation/__init__.py"),
    "README.md says Version": f"Version **{v}**" in read("README.md"),
    "CHANGELOG.md newest section": re.search(r"^## (\d+\.\d+\.\d+)", read("CHANGELOG.md"), re.M).group(1) == v,
    f"RELEASE_NOTES_{v}.md exists": os.path.exists(os.path.join(root, "docs", "release-notes", f"RELEASE_NOTES_{v}.md")),
    "dev/guitest41.py checks it": f'__version__ == "{v}"' in read("dev/guitest41.py"),
    "three digits": re.fullmatch(r"\d+\.\d+\.\d+", v) is not None,
}
bad = 0
for k, ok in checks.items():
    print("ok  " if ok else "FAIL", k)
    bad += not ok
print(f"version_check: version {v}, {len(checks) - bad} of {len(checks)} agree")
sys.exit(1 if bad else 0)
