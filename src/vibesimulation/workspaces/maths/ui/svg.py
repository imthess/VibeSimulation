"""Save what a Tk canvas shows as an .svg picture (opens in any browser, Inkscape, Word ...). Handles lines, polygons, rectangles, ovals, text and images."""
import base64


def canvas_svg(cv):
    w, h = cv.winfo_width(), cv.winfo_height()
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="11">']
    def col(c):
        if not c: return "none"
        r, g, b = (v // 257 for v in cv.winfo_rgb(c)); return f"#{r:02x}{g:02x}{b:02x}"
    def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;")
    out.append(f'<rect width="{w}" height="{h}" fill="{col(cv.cget("bg"))}"/>')
    for i in cv.find_all():
        tp, c = cv.type(i), cv.coords(i)
        if tp == "rectangle": out.append(f'<rect x="{min(c[0], c[2]):.1f}" y="{min(c[1], c[3]):.1f}" width="{abs(c[2] - c[0]):.1f}" height="{abs(c[3] - c[1]):.1f}" fill="{col(cv.itemcget(i, "fill"))}" stroke="{col(cv.itemcget(i, "outline"))}"/>')
        elif tp == "polygon":
            ow = cv.itemcget(i, "width"); out.append('<polygon points="' + " ".join(f"{c[j]:.1f},{c[j + 1]:.1f}" for j in range(0, len(c), 2)) + f'" fill="{col(cv.itemcget(i, "fill"))}" stroke="{col(cv.itemcget(i, "outline"))}" stroke-width="{ow}" stroke-linejoin="round"/>')
        elif tp == "oval": out.append(f'<ellipse cx="{(c[0] + c[2]) / 2:.1f}" cy="{(c[1] + c[3]) / 2:.1f}" rx="{abs(c[2] - c[0]) / 2:.1f}" ry="{abs(c[3] - c[1]) / 2:.1f}" fill="{col(cv.itemcget(i, "fill"))}"/>')
        elif tp == "line" and len(c) >= 4:
            da = ' stroke-dasharray="4 3"' if cv.itemcget(i, "dash") else ""
            out.append('<polyline points="' + " ".join(f"{c[j]:.1f},{c[j + 1]:.1f}" for j in range(0, len(c) - 1, 2)) + f'" fill="none" stroke="{col(cv.itemcget(i, "fill"))}" stroke-width="{cv.itemcget(i, "width")}"{da}/>')
        elif tp == "text":
            anc = cv.itemcget(i, "anchor"); ta = "end" if "e" in anc else "start" if "w" in anc else "middle"
            out.append(f'<text x="{c[0]:.1f}" y="{c[1] + (10 if anc.startswith("n") else 4 if anc in ("e", "w", "center") else 0):.1f}" text-anchor="{ta}" fill="{col(cv.itemcget(i, "fill"))}">{esc(cv.itemcget(i, "text"))}</text>')
        elif tp == "image":
            try:
                data = cv.tk.call(cv.itemcget(i, "image"), "data", "-format", "png"); data = data if isinstance(data, bytes) else bytes(data)
                out.append(f'<image x="{c[0]:.0f}" y="{c[1]:.0f}" xlink:href="data:image/png;base64,{base64.b64encode(data).decode()}"/>')
            except Exception: pass          # a Tk build without PNG output: the picture is saved without the colour map
    out.append("</svg>"); return "\n".join(out)
