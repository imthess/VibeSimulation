"""Turns Lab (MATLAB-style) text into tokens. Handles the awkward bits: ' as transpose or quote, spaces separating matrix elements, ... continuation, % comments."""
from .values import LabError

KEYWORDS = {"if", "elseif", "else", "end", "for", "while", "function", "return", "break", "continue", "switch", "case", "otherwise", "try", "catch", "global", "persistent"}
OPS3 = ("...",)
OPS2 = ("==", "~=", "!=", "<=", ">=", "&&", "||", ".*", "./", ".\\", ".^", ".'")
OPS1 = "+-*/\\^<>=&|~!:,;()[]{}@.'"
VALUE_END = ("num", "id", "str", ")", "]", "}", "'", ".'", "end")


class Tok:
    __slots__ = ("k", "v", "line", "sp", "raw")
    def __init__(self, k, v, line, sp=False): self.k, self.v, self.line, self.sp, self.raw = k, v, line, sp, None
    def __repr__(self): return f"{self.k}:{self.v}"


def tokenize(src):
    toks, i, n, line = [], 0, len(src), 1; stack = []
    def inside(): return stack and stack[-1] in "[{"
    while i < n:
        ch = src[i]; sp = False
        if ch in " \t\r":
            while i < n and src[i] in " \t\r": i += 1
            sp = True
            if i >= n: break
            ch = src[i]
        # comments and block comments
        if ch == "%" or (ch == "#" and not (i + 1 < n and src[i + 1] == "{")):
            if src.startswith("%{", i) and src[i + 2:src.find("\n", i) if src.find("\n", i) >= 0 else n].strip() == "" and (not toks or toks[-1].k == "nl"):
                j = src.find("%}", i)
                if j < 0: j = n
                line += src.count("\n", i, j); i = j + 2; continue
            while i < n and src[i] != "\n": i += 1
            continue
        if src.startswith("...", i):
            while i < n and src[i] != "\n": i += 1
            i += 1; line += 1; sp = True
            if i < n:
                while i < n and src[i] in " \t\r": i += 1
            ch = src[i] if i < n else ""
            if not ch: break
        if ch == "\n":
            if inside(): toks.append(Tok(";", ";", line, sp))
            elif not stack: toks.append(Tok("nl", "\n", line))
            i += 1; line += 1; continue
        starts_value = False
        # element separation inside [ ] and { }
        def begins_value():
            c = src[i]; nxt = src[i + 1] if i + 1 < n else ""
            if c.isalnum() or c in "_\"'([{@": return True
            if c == "." and nxt.isdigit(): return True
            if c in "~!" and nxt != "=": return True
            if c in "+-" and nxt not in " \t=" and nxt != "": return True
            return False
        if sp and inside() and toks and toks[-1].k in VALUE_END and begins_value() and not (toks[-1].k == "id" and False):
            toks.append(Tok(",", ",", line))
        if ch.isdigit() or (ch == "." and i + 1 < n and src[i + 1].isdigit()):
            j = i
            if src.startswith(("0x", "0X"), i):
                j = i + 2
                while j < n and src[j] in "0123456789abcdefABCDEF": j += 1
                toks.append(Tok("num", float(int(src[i:j], 16)), line, sp)); i = j; continue
            while j < n and src[j].isdigit(): j += 1
            if j < n and src[j] == "." and not (j + 1 < n and src[j + 1] in "*/\\^'"): 
                j += 1
                while j < n and src[j].isdigit(): j += 1
            if j < n and src[j] in "eEdD" and (j + 1 < n and (src[j + 1].isdigit() or (src[j + 1] in "+-" and j + 2 < n and src[j + 2].isdigit()))):
                j += 2
                while j < n and src[j].isdigit(): j += 1
            text = src[i:j].replace("d", "e").replace("D", "e"); v = float(text)
            if j < n and src[j] in "ij" and not (j + 1 < n and (src[j + 1].isalnum() or src[j + 1] == "_")): v = complex(0, v); j += 1
            t = Tok("num", v, line, sp); t.raw = src[i:j]; toks.append(t); i = j; continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"): j += 1
            w = src[i:j]
            if w == "end" and stack: toks.append(Tok("end", "end", line, sp))                  # end inside an index
            elif w in KEYWORDS: toks.append(Tok("kw", w, line, sp))
            else: toks.append(Tok("id", w, line, sp))
            i = j; continue
        if ch == '"' or (ch == "'" and not (toks and toks[-1].k in VALUE_END and not (sp and inside()))):
            q = ch; j = i + 1; out = []
            while True:
                if j >= n or src[j] == "\n": raise LabError("unterminated text", line)
                if src[j] == q:
                    if j + 1 < n and src[j + 1] == q: out.append(q); j += 2; continue
                    break
                if q == '"' and src[j] == "\\" and j + 1 < n:
                    out.append({"n": "\n", "t": "\t", "\\": "\\", '"': '"'}.get(src[j + 1], "\\" + src[j + 1])); j += 2; continue
                out.append(src[j]); j += 1
            toks.append(Tok("str", "".join(out), line, sp)); i = j + 1; continue
        for L, group in ((2, OPS2),):
            if src[i:i + 2] in group:
                t = src[i:i + 2]; toks.append(Tok("op", "~=" if t == "!=" else t, line, sp)); i += 2; break
        else:
            if ch in OPS1:
                if ch in "([{": stack.append(ch)
                elif ch in ")]}":
                    if stack: stack.pop()
                if ch in ")]}": toks.append(Tok(ch, ch, line, sp))
                elif ch in "([{": toks.append(Tok(ch, ch, line, sp))
                elif ch in ",;": toks.append(Tok(ch, ch, line, sp))
                elif ch == "'": toks.append(Tok("'", "'", line, sp))
                else: toks.append(Tok("op", "~" if ch == "!" else ch, line, sp))
                i += 1; continue
            raise LabError(f"unexpected character '{ch}'", line)
        # (2-char operator consumed above)
        if toks and toks[-1].v == ".'": toks[-1].k = ".'"
    toks.append(Tok("nl", "\n", line)); toks.append(Tok("eof", "", line)); return toks
