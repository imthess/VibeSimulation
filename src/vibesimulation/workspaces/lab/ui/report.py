"""Writes a report (HTML or Markdown) from the sections of a script: the code, what it printed, and the figures."""
import html
import os


def build_report(path, results, svgs, title):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".md", ".markdown"):
        base = os.path.splitext(path)[0]; lines = [f"# {title}", ""]
        for txt, out in results:
            lines += ["```matlab", txt.strip("\n"), "```", ""]
            if out.strip(): lines += ["```text", out.rstrip(), "```", ""]
        for k, (name, svg) in enumerate(svgs):
            fn = f"{base}_figure{k + 1}.svg"; open(fn, "w", encoding="utf-8").write(svg); lines += [f"![{name}]({os.path.basename(fn)})", ""]
        open(path, "w", encoding="utf-8").write("\n".join(lines))
        return
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title><style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;line-height:1.5}}pre{{background:#f4f4f6;padding:.8rem;border-radius:6px;overflow:auto}}pre.out{{background:#fff;border-left:3px solid #2f6fed}}figure{{margin:1rem 0}}svg{{max-width:100%;height:auto}}</style></head><body><h1>{html.escape(title)}</h1>"]
    for txt, out in results:
        parts.append(f"<pre>{html.escape(txt.strip(chr(10)))}</pre>")
        if out.strip(): parts.append(f"<pre class='out'>{html.escape(out.rstrip())}</pre>")
    for name, svg in svgs: parts.append(f"<figure><figcaption>{html.escape(name)}</figcaption>{svg}</figure>")
    parts.append("</body></html>"); open(path, "w", encoding="utf-8").write("".join(parts))
