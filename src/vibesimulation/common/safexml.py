"""Reading XML from files that may come from somebody else (a .circ project, an exported list).
Python's XML reader already refuses external entities; this also refuses any DOCTYPE or ENTITY declaration (none of the formats the app reads uses them; they are how "billion laughs" memory bombs
are built) and files over a size limit, before the parser sees them."""
import re
import xml.etree.ElementTree as ET  # nosec B405

MAX_BYTES = 50_000_000
_BAD = re.compile(r"<!\s*(?:doctype|entity)", re.I)
_BAD_B = re.compile(rb"<!\s*(?:doctype|entity)", re.I)


def check(text):
    n = len(text)
    if n > MAX_BYTES: raise ValueError(f"This XML file is too large ({n:,} characters; the limit is {MAX_BYTES:,}).")
    # the whole file is searched (a DOCTYPE may follow any amount of comment padding), case-insensitively, and also when the file is UTF-16
    bad = _BAD.search(text) if isinstance(text, str) else (_BAD_B.search(text) or (b"\x00" in text[:8] and _BAD.search(text.decode("utf-16", "ignore"))))
    if bad: raise ValueError("This XML file declares entities or a DOCTYPE, which the app does not accept (it could be an attack on memory).")
    return text


def fromstring(text): return ET.fromstring(check(text))  # nosec B314


def parse(path):
    with open(path, "rb") as fh: data = fh.read(MAX_BYTES + 1)
    return ET.ElementTree(ET.fromstring(check(data)))  # nosec B314


ParseError = ET.ParseError
