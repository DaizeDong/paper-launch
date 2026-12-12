"""Built-PDF checks and the release-check runner.

font_check reads the glyph sizes that actually print in the built PDF, so any scaling LaTeX applies
is already in the numbers. Figure text is every span whose font is not a body font; it belongs to
the figure whose "Figure N:" caption is the nearest one below it on the page. Table text is read
from the lines between a "Table N:" caption and the next caption, heading or footnote zone.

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
