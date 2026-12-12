"""Built-PDF checks and the release-check runner.

font_check reads the glyph sizes that actually print in the built PDF, so any scaling LaTeX applies
is already in the numbers. Figure text is every span whose font is not a body font; it belongs to
the figure whose "Figure N:" caption is the nearest one below it on the page. Table text is read
from the lines between a "Table N:" caption and the next caption, heading or footnote zone.

typeset_check reads the built PDF's text lines and positions and reports page-layout faults: the
abstract past page 1, widows, orphans, a heading at a page foot, a mostly blank float-only page, a
float printed too far after its first citation, and one-word last lines.

release_check runs the steps a launch lists under `release_check.steps`, in order, stops at the
first failing step that is not advisory, and then prints the manual steps.
"""
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

FONT_DEFAULTS = {"figure_label_min": 7.5, "figure_number_min": 8.0, "table_min": 8.0,
                 "body_fonts": ["LM", "CM", "MSBM", "MSAM", "SFRM", "SFBX"], "body_tex": None,
                 "figure_pattern": r"\\includegraphics\[[^\]]*\]\{(?:[^}]*/)?([\w-]+)\.pdf\}",
                 "footnote_zone_pt": 132}
NUMBER = re.compile(r"^[\u2212\-+<>]?\d[\d,]*(\.\d+)?\s*[%\u00d7]?$")


def _fitz():
    try:
        import fitz
    except ImportError:
        sys.exit("font and page checks need PyMuPDF: pip install pymupdf")
    return fitz


def _line_text(line):
    return "".join(s["text"] for s in line["spans"]).strip()


def font_check(cfg):
    """Returns (report lines, violations). cfg is launch.json `fontcheck`; `pdf` is required."""
    fitz = _fitz()
    o = dict(FONT_DEFAULTS, **cfg)
    if not o.get("pdf"):
        return [], ["fontcheck has no pdf in launch.json"]
    doc = fitz.open(o["pdf"])
    body_fonts = tuple(o["body_fonts"])
    included = None
    if o.get("body_tex"):
        included = re.findall(o["figure_pattern"], Path(o["body_tex"]).read_text(encoding="utf-8"))
    out, bad = [], []
    spans, pages = defaultdict(list), {}
    for page in doc:
        lines = [l for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
        caps = [(l["bbox"][1], int(m.group(1))) for l in lines if (m := re.match(r"Figure (\d+):", _line_text(l)))]
        for l in lines:
            for s in l["spans"]:
                if not s["text"].strip() or s["font"].startswith(body_fonts):
                    continue
                below = [(y, n) for y, n in caps if y >= s["bbox"][3] - 1]
                if not below:
                    bad.append(f"page {page.number + 1}: figure text {s['text'].strip()!r} ({s['font']}) has no caption below it")
                    continue
                n = min(below)[1]
                spans[n].append((s["size"], s["text"].strip()))
                pages[n] = page.number + 1
    numbers = range(1, len(included) + 1) if included is not None else sorted(spans)
    for n in numbers:
        name = included[n - 1] if included is not None else ""
        got = spans.get(n)
        if not got:
            bad.append(f"Figure {n} ({name}): no figure text measured in the PDF")
            continue
        small, small_t = min(got)
        nums = [g for g in got if NUMBER.match(g[1])]
        line = f"Figure {n}{' (' + name + ')' if name else ''}, page {pages[n]}: {len(got)} spans, smallest {small:.1f} pt ({small_t!r})"
        if nums:
            line += f", smallest number {min(nums)[0]:.1f} pt"
        out.append(line)
        if small < o["figure_label_min"] - 0.05:
            bad.append(f"{line}; every label needs >= {o['figure_label_min']} pt")
        if nums and min(nums)[0] < o["figure_number_min"] - 0.05:
            bad.append(f"{line}; numbers need >= {o['figure_number_min']} pt")
    if included is not None:
        extra = sorted(set(spans) - set(numbers))
        if extra:
            bad.append(f"figure text attributed to captions {extra} with no included figure")
    for page in doc:
        lines = [l for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
        for i, l in enumerate(lines):
            m = re.match(r"Table (\d+):", _line_text(l))
            if not m:
                continue
            sizes = []
            for t in lines[i + 1:]:
                if re.match(r"(Figure|Table) \d+:", _line_text(t)) or any(s["size"] > 11 for s in t["spans"]):
                    break
                if t["bbox"][1] > page.rect.height - o["footnote_zone_pt"]:
                    break
                sizes += [s["size"] for s in t["spans"] if len(s["text"].strip()) > 1]
            if sizes:
                line = f"Table {m.group(1)}, page {page.number + 1}: smallest text {min(sizes):.1f} pt"
                out.append(line)
                if min(sizes) < o["table_min"] - 0.05:
                    bad.append(f"{line}; needs >= {o['table_min']} pt")
    return out, bad


# ---------------------------------------------------------------- typeset check

TYPESET_DEFAULTS = {"abstract_heading": "Abstract", "end_heading": "References", "plain_headings": ["References", "Appendix"],
                    "widow_lines": 2, "heading_foot_frac": 0.15, "floatpage_blank_max": 0.40, "float_distance_max": 1,
                    "exempt_intro": True, "runt_fail": ["abstract", "caption"], "page_number_zone": 0.88,
                    "caption_pattern": r"^(Figure|Table) (\d+):", "warn": []}
HEADING_NO = re.compile(r"^(?:\d+(?:\.\d+)*|[A-Z](?:\.\d+)*)$")


class _Line:
    def __init__(self, page, bbox, text, size, bold, block):
        self.page, self.text, self.size, self.bold, self.block = page, text, size, bold, block
        self.x0, self.y0, self.x1, self.y1 = bbox


def _typeset_lines(doc, body_fonts):
    """Text lines per page in reading order, pieces on one baseline merged; figure-internal text dropped."""
    pages = []
    for p in doc:
        raw = []
        for bi, b in enumerate(p.get_text("dict")["blocks"]):
            if b["type"] != 0:
                continue
            for ln in b["lines"]:
                spans = [s for s in ln["spans"] if s["text"].strip()]
                if not spans or not any(s["font"].startswith(tuple(body_fonts)) for s in spans):
                    continue
                main = max(spans, key=lambda s: len(s["text"]))
                raw.append([list(ln["bbox"]), "".join(s["text"] for s in ln["spans"]), round(main["size"], 1),
                            bool(spans[0]["flags"] & 16) or "Bold" in spans[0]["font"], bi])
        raw.sort(key=lambda r: r[0][3])
        groups = []
        for r in raw:
            if groups and abs(groups[-1][0][0][3] - r[0][3]) < 2.5:
                groups[-1].append(r)
            else:
                groups.append([r])
        merged = []
        for g in groups:
            g.sort(key=lambda r: r[0][0])
            m = [list(g[0][0])] + g[0][1:]
            for r in g[1:]:
                m[1] += (" " if r[0][0] - m[0][2] > 1 else "") + r[1]
                m[0] = [min(m[0][0], r[0][0]), min(m[0][1], r[0][1]), max(m[0][2], r[0][2]), max(m[0][3], r[0][3])]
                m[2] = max(m[2], r[2])
            merged.append(m)
        pages.append([_Line(p.number, *r) for r in merged])
    return pages


def typeset_check(cfg):
    """Page-layout check of a built PDF. Returns (page count, failures, notes), each item (page, kind, message).

    cfg is launch.json `typeset`; `pdf` is required. Kinds: abstract (not wholly on page 1), orphan (first
    line alone at a page foot), widow (last lines alone at a page top), heading (in the bottom band with no
    text after it), floatpage (float-only page too blank), distance (float too many pages after its first
    citation), runt (one-word last line; fails in `runt_fail` places, otherwise a note). Kinds in `warn`
    become notes."""
    import statistics
    o = dict(TYPESET_DEFAULTS, **{k: v for k, v in cfg.items() if v is not None})
    o.setdefault("body_fonts", FONT_DEFAULTS["body_fonts"])
    doc = _fitz().open(o["pdf"])
    pages = _typeset_lines(doc, o["body_fonts"])
    allines = [l for pg in pages for l in pg]
    if not allines:
        return len(doc), [(1, "abstract", "no body text found; check typeset.body_fonts")], []
    body = statistics.mode(l.size for l in allines)
    for p, pg in zip(doc, pages):
        while pg and re.fullmatch(r"\d+|[ivxlc]+", pg[-1].text.strip()) and pg[-1].y0 > o["page_number_zone"] * p.rect.height:
            pg.pop()
    plain = set(o["plain_headings"])
    is_body = lambda l: abs(l.size - body) <= 0.4 and not (l.bold and HEADING_NO.match(l.text.split(" ")[0]))

    def is_heading(l):
        big = l.bold and l.size >= body + 0.6
        return big and (bool(HEADING_NO.match(l.text.split(" ")[0])) and len(l.text.split()) > 1 or l.text.strip() in plain)

    cap_re = re.compile(o["caption_pattern"])
    captions, cap_ids, cap_blocks = {}, set(), []
    for pg in pages:
        blocks = {}
        for l in pg:
            blocks.setdefault(l.block, []).append(l)
        for bl in blocks.values():
            m = cap_re.match(bl[0].text)
            if m and bl[0].size < body + 0.2:
                captions.setdefault((m.group(1), m.group(2)), bl[0].page)
                cap_ids.update(id(l) for l in bl)
                cap_blocks.append(bl)
    flow = [[l for l in pg if is_body(l) and id(l) not in cap_ids] for pg in pages]
    flat = [l for pg in flow for l in pg]
    if not flat:
        return len(doc), [(1, "abstract", "no running text found; check typeset.body_fonts")], []
    top, bottom = min(l.y0 for l in flat), max(l.y1 for l in flat)
    right = sorted(l.x1 for l in flat)[int(0.9 * (len(flat) - 1))]
    left = statistics.mode(round(l.x0) for l in flat)
    gaps = [b.y0 - a.y0 for pg in flow for a, b in zip(pg, pg[1:]) if 0 < b.y0 - a.y0 < 30] or [12]
    lead = statistics.mode(round(g) for g in gaps)
    full = lambda l: l.x1 >= right - 4
    display = lambda l: l.x0 > left + 25 and l.x1 < right - 25
    fails, notes = [], []
    runt_fail = set(o["runt_fail"])
    heads = [l for l in allines if is_heading(l)]

    if o["abstract_heading"]:
        ab = next((l for l in pages[0] if l.text.strip() == o["abstract_heading"] and l.bold), None)
        first_sec = heads[0] if heads else None
        if ab is None or first_sec is None:
            fails.append((1, "abstract", f"no '{o['abstract_heading']}' heading on page 1 or no section heading"))
        else:
            region = [l for l in allines if (ab.page, ab.y0) < (l.page, l.y0) < (first_sec.page, first_sec.y0)
                      and id(l) not in cap_ids and l.size >= body - 1.5]
            spill = [l for l in region if l.page > 0]
            if spill:
                fails.append((spill[0].page + 1, "abstract", f"{len(spill)} abstract line(s) past page 1: \"{spill[0].text[:60]}\""))
            paras = [l for l in region if not l.text.startswith("Keywords")]
            if len(paras) > 1 and len(paras[-1].text.split()) == 1:
                (fails if "abstract" in runt_fail else notes).append(
                    (paras[-1].page + 1, "runt", f"abstract ends on a one-word line: \"{paras[-1].text}\""))

    def starts_para(pg, i):
        a, b = pg[i - 1], pg[i]
        between = [l for l in pages[b.page] if a.y1 <= l.y0 < b.y0 and (is_heading(l) or id(l) in cap_ids)]
        return bool(between) or not full(a) or b.y0 - a.y0 > lead + 3

    for n in range(1, len(flow)):
        prev, cur = flow[n - 1], flow[n]
        if not prev or not cur or not full(prev[-1]) or display(prev[-1]):
            continue
        if len(prev) == 1 or starts_para(prev, len(prev) - 1):
            fails.append((n, "orphan", f"first line alone at the page foot: \"{prev[-1].text[:60]}\""))
        k = 0
        for i, l in enumerate(cur):
            if i and starts_para(cur, i):
                break
            k += 1
            if not full(l) and not display(l):
                break
        if k <= int(o["widow_lines"]) and not (k == len(cur) and full(cur[-1])):
            fails.append((n + 1, "widow", f"last {k} line(s) alone at the page top: \"{cur[0].text[:60]}\""))

    band = bottom - float(o["heading_foot_frac"]) * (bottom - top)
    for l in heads:
        if l.y0 > band and not [f for f in flow[l.page] if f.y0 > l.y0]:
            fails.append((l.page + 1, "heading", f"heading at the page foot with no text after it: \"{l.text[:60]}\""))

    for p in doc:
        if flow[p.number] or not any(id(l) in cap_ids for l in pages[p.number]):
            continue
        spans = sorted((max(r[1][1], top), min(r[1][3], bottom)) for r in p.get_bboxlog()
                       if r[1][3] > top and r[1][1] < bottom and r[1][3] - r[1][1] < bottom - top)
        covered, a0, b0 = 0.0, None, None
        for a, b in spans:
            if b0 is None or a > b0:
                covered += (b0 - a0) if b0 is not None else 0
                a0, b0 = a, b
            else:
                b0 = max(b0, b)
        covered += (b0 - a0) if b0 is not None else 0
        blank = 1 - covered / (bottom - top)
        if blank > float(o["floatpage_blank_max"]):
            fails.append((p.number + 1, "floatpage", f"float-only page {blank:.0%} blank"))

    end_page = next((l.page for l in heads if l.text.strip() == o["end_heading"]), len(doc))
    after = (heads[1].page, heads[1].y0) if o["exempt_intro"] and len(heads) > 1 else (-1, 0)
    page_text = [" ".join(l.text for l in pg if (l.page, l.y0) > after).replace("\u00a0", " ") for pg in flow]
    for (kind, num), fpage in sorted(captions.items(), key=lambda kv: kv[1]):
        pat = re.compile(rf"\b{kind}s? (?:\d+(?:, | and |\u2013|-))*{re.escape(num)}\b")
        cites = [i for i, t in enumerate(page_text) if pat.search(t) and (fpage < end_page or i >= end_page)]
        if cites and fpage - cites[0] > int(o["float_distance_max"]):
            fails.append((fpage + 1, "distance", f"{kind} {num} printed on page {fpage + 1}, first cited on page {cites[0] + 1}"))

    for bl in cap_blocks:
        if len(bl) > 1 and len(bl[-1].text.split()) == 1:
            (fails if "caption" in runt_fail else notes).append(
                (bl[-1].page + 1, "runt", f"caption ends on a one-word line: \"{bl[0].text[:30]}... {bl[-1].text}\""))
    for pg in flow:
        for i, l in enumerate(pg):
            if i and full(pg[i - 1]) and not full(l) and not display(l) and len(l.text.split()) == 1 \
                    and (i + 1 == len(pg) or starts_para(pg, i + 1)):
                (fails if "body" in runt_fail else notes).append(
                    (l.page + 1, "runt", f"paragraph ends on a one-word line: \"{pg[i - 1].text[-40:]} / {l.text}\""))
    warn = set(o["warn"])
    notes += [f for f in fails if f[1] in warn]
    fails = [f for f in fails if f[1] not in warn]
    return len(doc), sorted(fails), sorted(notes)


# ---------------------------------------------------------------- release check

class StepFailed(Exception):
    pass


def _env(rc, step):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    pre = list(rc.get("path_prepend") or []) + list(step.get("path_prepend") or [])
    if pre:
        env["PATH"] = os.pathsep.join(pre + [env.get("PATH", "")])
    env.update({k: str(v) for k, v in (step.get("env") or {}).items()})
    return env


def _cmd(argv):
    return [sys.executable if a == "python" else a for a in argv]


def _reachable(url):
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15)
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False
    return True


def _text(path):
    if str(path).lower().endswith(".pdf"):
        return "".join(p.get_text() for p in _fitz().open(path))
    return Path(path).read_text(encoding="utf-8", errors="replace")


def run_step(step, rc, spec, audit_fn):
    kind = step.get("kind", "cmd")
    if kind == "cmd":
        if step.get("reachable") and not _reachable(step["reachable"]):
            raise StepFailed(f"skipped: {step['reachable']} is unreachable")
        cmds = step.get("cmds") or [{"cmd": step["cmd"], "cwd": step.get("cwd")}]
        last = ""
        for c in cmds:
            r = subprocess.run(_cmd(c["cmd"]), cwd=c.get("cwd") or step.get("cwd"), env=_env(rc, step),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            last = (r.stdout + r.stderr).strip()
            if r.returncode:
                raise StepFailed(f"{' '.join(c['cmd'])} exited {r.returncode}\n" + "\n".join(last.splitlines()[-int(step.get('show_on_fail', 30)):]))
        return last.splitlines()[-int(step.get("show", 1)):] if last else []
    if kind == "latex_log":
        log = Path(step["log"]).read_text(encoding="utf-8", errors="replace")
        problems = re.findall(r"(?m)^.*(?:undefined|multiply defined|LaTeX Error|File `.*' not found).*$", log)
        over = [float(x) for x in re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log)]
        limit = float(step.get("overfull_max_pt", 1.0))
        if problems:
            raise StepFailed("; ".join(sorted(set(problems))[:5]))
        if any(x > limit for x in over):
            raise StepFailed(f"{sum(x > limit for x in over)} overfull line(s) wider than {limit} pt; see {step['log']}")
        return ["clean"]
    if kind == "fontcheck":
        out, bad = font_check(dict(spec.get("fontcheck") or {}, **(step.get("fontcheck") or {})))
        if bad:
            raise StepFailed("\n".join(out + [f"{len(bad)} violation(s)"] + bad))
        return out + ["font check: clean"]
    if kind == "typeset":
        n, bad, notes = typeset_check(dict(spec.get("typeset") or {}, **(step.get("typeset") or {})))
        out = [f"FAIL p{pg:02d} {k:9s} {m}" for pg, k, m in bad] + [f"note p{pg:02d} {k:9s} {m}" for pg, k, m in notes]
        if bad:
            raise StepFailed("\n".join(out + [f"typeset: {n} pages, {len(bad)} failure(s), {len(notes)} note(s)"]))
        return out + [f"typeset: {n} pages, clean" + (f", {len(notes)} note(s)" if notes else "")]
    if kind == "layout":
        files = step.get("files") or {}
        cache, lines, ok = {}, [], True
        for a in step.get("assert", []):
            label = a["file"]
            if label not in cache:
                cache[label] = _text(files.get(label, label))
            t = cache[label]
            good = all(x in t for x in a.get("contains", [])) and not any(x in t for x in a.get("absent", []))
            ok &= good
            lines.append(("ok   " if good else "FAIL ") + a.get("what", label))
        if not ok:
            raise StepFailed("\n".join(lines))
        return lines
    if kind == "audit":
        rep = audit_fn()
        if not rep["ok"]:
            raise StepFailed("\n".join(["audit problems:"] + rep["problems"][:30]))
        return ["audit: clean"]
    if kind == "links":
        src = _text(step.get("file") or spec["paper"])
        urls = sorted(set(re.findall(r"\]\((https?://[^)\s]+)\)", src)))
        dead = []
        for u in urls:
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                    if r.status >= 400:
                        dead.append(f"{u} ({r.status})")
            except Exception as e:  # sites that refuse scripts are left for a look by hand
                dead.append(f"{u} ({e})")
        return [f"{len(urls)} links, {len(dead)} not opened by script"] + [f"  check by hand: {d}" for d in dead]
    if kind == "render":
        fitz = _fitz()
        out = Path(step["out"])
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.png"):
            f.unlink()
        doc = fitz.open(step["pdf"])
        for p in doc:
            p.get_pixmap(dpi=int(step.get("dpi", 100))).save(out / f"p{p.number + 1:02d}.png")
        return [f"{len(doc)} pages in {out}"]
    raise StepFailed(f"unknown step kind {kind!r}")


def release_check(spec, audit_fn, skip=(), start=1):
    """Runs launch.json `release_check`; returns 0 when every non-advisory step passed."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rc = spec.get("release_check") or {}
    steps = rc.get("steps") or []
    if not steps:
        print("launch.json has no release_check.steps")
        return 1
    for k, step in enumerate(steps, 1):
        name = step.get("name") or step.get("kind", "cmd")
        if k < start or step.get("kind", "cmd") in skip or any(x.lower() in name.lower() for x in skip):
            print(f"\n[{k}] {name}: skipped")
            continue
        print(f"\n[{k}] {name}" + (" (advisory)" if step.get("advisory") else ""))
        try:
            for line in run_step(step, rc, spec, audit_fn):
                print(line)
        except StepFailed as e:
            print(str(e))
            if not step.get("advisory"):
                print(f"\nFAILED at step {k}: {name}")
                return 1
    manual = rc.get("manual") or []
    if manual:
        print("\nAutomatic steps passed. Now, in order:")
        for k, m in enumerate(manual):
            print(f"  {chr(65 + k)}. {m}")
    return 0
