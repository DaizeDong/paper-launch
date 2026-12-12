"""Protected paragraph polish for a Markdown paper.

The model only ever sees polishable text units: one-line prose paragraphs, captions and one-line
bullets, each without its bold lead-in. Everything structural (headings, images, tables, math
blocks, HTML blocks named in `protect_div_classes`, footnote definitions, code, placeholder lines,
multi-line paragraphs, everything after a stop heading such as References, and each frozen
paragraph with the list right after it) is copied verbatim and never leaves this process.

Every reply unit passes a fidelity gate (numbers, citations, inline math, cross-references,
footnotes, bold, italics, links, code, glossary and protected terms, length ratio, no dashes,
no new semicolons) or keeps its original text. The merged output is split again and must match
the source's protected blocks byte for byte and its unit sequence one to one; otherwise nothing
is written.
"""
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LEAD_RE = re.compile(r"^((?:\*\*[^*\n]+?\*\*\s*)+)")
BULLET_RE = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)")
NUM_RE = re.compile(r"(?<![A-Za-z-])\d[\d,.]*%?")
CITE_RE = re.compile(r"\[@[^\]]+\]")
MATH_RE = re.compile(r"(?<!\\)\$[^$\n]+?(?<!\\)\$")
XREF_RE = re.compile(r"\b(Figure|Table|Section|Appendix|Eq\.|Equation)s?\s+(\(?\d+(?:\.\d+)?[a-z]?\)?|[A-Z]\b)")
FOOT_RE = re.compile(r"\[\^[^\]]+\]")
ITAL_RE = re.compile(r"(?<![*\w])\*(?!\*)([^*\n]+?)(?<!\*)\*(?![*\w])")
BOLD_RE = re.compile(r"\*\*[^*\n]+?\*\*")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
CODE_RE = re.compile(r"`[^`\n]+`")
DASH_RE = re.compile("[—–]")

DEFAULTS = {"frozen": [], "protect_div_classes": ["abstract"], "stop_headings": ["References"],
            "protected_terms": [], "names_from_table": None, "glossary": None, "ratio": [0.7, 1.3],
            "batch": 30, "workers": 4, "instructions": ""}

SYSTEM = ("You polish units of a research paper written by its author. Each unit is one paragraph, caption "
          "or list item without its bold lead-in. Improve clarity and flow at the sentence level only: fix "
          "awkward wording, vague references and clumsy transitions, and keep the author's claims, order "
          "and register. Keep every number, citation like [@key], $math$, cross-reference (Figure 3, "
          "Table 2, Section 4.1, Eq. (2)), footnote marker, **bold**, *italic*, link and `code` exactly as "
          "given, and keep each term and name the same. Do not add em or en dashes or new semicolons, "
          "keep the length within about 20 percent, and return a unit unchanged when it already reads well. "
          'Return only JSON: {"units": [{"id": "...", "text": "..."}]} with one entry per input unit.')


def options(spec):
    o = dict(DEFAULTS)
    o.update(spec.get("polish") or {})
    o["source"] = o.get("source") or spec["paper"]
    return o


# ---------------------------------------------------------------- split

class Block:
    """kind 'P' is protected raw text; 'U' is a unit: prefix + body + suffix."""

    def __init__(self, kind, raw="", prefix="", body="", suffix="", section="", ukind=""):
        self.kind, self.raw = kind, raw
        self.prefix, self.body, self.suffix = prefix, body, suffix
        self.section, self.ukind, self.id = section, ukind, ""

    def text(self):
        return self.raw if self.kind == "P" else self.prefix + self.body + self.suffix


def _unit(raw, section, ukind, bullet=""):
    core = raw[len(bullet):]
    stripped = core.rstrip()
    suffix = core[len(stripped):]
    lead_ws = stripped[: len(stripped) - len(stripped.lstrip())]
    stripped = stripped.lstrip()
    m = LEAD_RE.match(stripped)
    lead = m.group(1) if m else ""
    body = stripped[len(lead):]
    if not body.strip():
        return Block("P", raw=raw)
    return Block("U", prefix=bullet + lead_ws + lead, body=body, suffix=suffix, section=section, ukind=ukind)


def split(src, opt):
    frozen = {p.strip() for p in opt["frozen"]}
    stops = re.compile(r"^#{1,6}\s+(" + "|".join(map(re.escape, opt["stop_headings"])) + r")\s*$") if opt["stop_headings"] else None
    divs = re.compile(r"<div\b[^>]*class=\"(" + "|".join(map(re.escape, opt["protect_div_classes"])) + r")\"") \
        if opt["protect_div_classes"] else None
    lines = src.splitlines(keepends=True)
    blocks, section, i, n = [], "", 0, len(lines)
    frozen_list_next = stopped = False

    def prot(s):
        if blocks and blocks[-1].kind == "P":
            blocks[-1].raw += s
        else:
            blocks.append(Block("P", raw=s))

    while i < n:
        ln = lines[i]
        s = ln.strip()
        if stopped or not s:
            prot(ln); i += 1; continue
        if s.startswith("#"):
            section = s.lstrip("#").strip()
            stopped = bool(stops and stops.match(s))
            prot(ln); i += 1; continue
        if s.startswith(("```", "~~~")):
            j = i + 1
            while j < n and not lines[j].strip().startswith(s[:3]):
                j += 1
            prot("".join(lines[i:j + 1])); i = j + 1; continue
        if s.startswith("$$"):
            j = i if (len(s) > 2 and s.endswith("$$")) else i + 1
            while j < n and j != i and not lines[j].strip().endswith("$$"):
                j += 1
            prot("".join(lines[i:j + 1])); i = j + 1; continue
        if divs and divs.match(s):
            depth, j = 0, i
            while j < n:
                depth += len(re.findall(r"<div\b", lines[j])) - len(re.findall(r"</div>", lines[j]))
                if depth <= 0:
                    break
                j += 1
            prot("".join(lines[i:j + 1])); i = j + 1; continue
        if s.startswith(("<", "![", "[^", "|")) or re.match(r"^\[\[[^\]]+\]\]$", s):
            prot(ln); i += 1; continue
        j = i
        while j < n and lines[j].strip() and not lines[j].strip().startswith(("#", "|", "![", "$$", "<", "```")):
            j += 1
        para = lines[i:j]
        if BULLET_RE.match(para[0]):
            items, cur = [], []
            for p in para:
                if BULLET_RE.match(p) and cur:
                    items.append(cur); cur = []
                cur.append(p)
            items.append(cur)
            if frozen_list_next:
                prot("".join(para))
            else:
                for it in items:
                    raw = "".join(it)
                    if len(it) > 1:
                        prot(raw); continue
                    blk = _unit(raw, section, "bullet", bullet=BULLET_RE.match(raw).group(1))
                    prot(blk.raw) if blk.kind == "P" else blocks.append(blk)
            frozen_list_next = False
        else:
            frozen_list_next = False
            raw = "".join(para)
            joined = raw.strip()
            if joined in frozen:
                prot(raw); frozen_list_next = True
            elif len(para) > 1:
                prot(raw)
            else:
                kind = "caption" if re.match(r"^\*\*(Figure|Table)\s+\d+", joined) else (
                    "leadin" if joined.startswith("**") else "prose")
                blk = _unit(raw, section, kind)
                prot(blk.raw) if blk.kind == "P" else blocks.append(blk)
        i = j
    if "".join(b.text() for b in blocks) != src:
        raise RuntimeError("split is not lossless")
    for k, b in enumerate(u for u in blocks if u.kind == "U"):
        b.id = f"u{k + 1:03d}"
    return blocks


# ---------------------------------------------------------------- gate

def load_terms(opt, src):
    terms = set(opt["protected_terms"])
    g = opt.get("glossary")
    if g and Path(g).exists():
        for k, v in json.loads(Path(g).read_text(encoding="utf-8")).items():
            terms.add(k)
            terms.update([v] if isinstance(v, str) else v if isinstance(v, list) else [])
    names = {t for t in terms if re.search(r"\d", t) and "-" in t and " " not in t}
    if opt.get("names_from_table"):
        m = re.search(r"\*\*" + re.escape(opt["names_from_table"]) + r"\..*?\n((?:\|.*\n)+)", src)
        for row in (m.group(1).splitlines()[2:] if m else []):
            for name in CITE_RE.sub("", row.strip("|").split("|")[0]).split(","):
                if name.strip():
                    names.add(name.strip())
    return sorted(terms - names, key=len, reverse=True), sorted(names, key=len, reverse=True)


def _alt(words, flags=0):
    return re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, words)) + r")(?![\w-])", flags) if words else None


def make_gate(terms, names, ratio):
    term_re, name_re = _alt(terms, re.I), _alt(names)
    term_set = {t.lower().replace("$", "") for t in terms}

    def bag(rx, t, grp=0, norm=lambda x: x):
        return Counter(norm(m.group(grp)) for m in rx.finditer(t)) if rx else Counter()

    def nomath(t):
        return MATH_RE.sub(" ", t)

    def nums(t):
        return Counter(x.rstrip(".,") for x in NUM_RE.findall(t))

    def semis(t):
        return CITE_RE.sub("", MATH_RE.sub("", t)).count(";")

    def xref(x):
        return re.sub(r"s?\s+", " ", x, count=1)

    def gate(orig, new):
        if not isinstance(new, str) or not new.strip():
            return ["empty reply"]
        why = []
        if "\n" in new.strip() or "\r" in new:
            why.append("newline in unit")
        if BULLET_RE.match(new) or new.lstrip().startswith(("#", "|", "![", "<", "$$", "**Figure", "**Table")):
            why.append("starts with Markdown structure")
        r = len(new) / max(1, len(orig))
        if not ratio[0] <= r <= ratio[1]:
            why.append(f"length ratio {r:.2f}")
        if DASH_RE.search(new):
            why.append("em or en dash")
        if semis(new) > semis(orig):
            why.append("new semicolon")
        for name, a, b in [
            ("numbers", nums(nomath(orig)), nums(nomath(new))),
            ("citations", bag(CITE_RE, orig), bag(CITE_RE, new)),
            ("inline math", bag(MATH_RE, orig), bag(MATH_RE, new)),
            ("cross-refs", bag(XREF_RE, orig, 0, xref), bag(XREF_RE, new, 0, xref)),
            ("footnotes", bag(FOOT_RE, orig), bag(FOOT_RE, new)),
            ("italics", bag(ITAL_RE, orig, 1), bag(ITAL_RE, new, 1)),
            ("bold", bag(BOLD_RE, orig), bag(BOLD_RE, new)),
            ("links", bag(LINK_RE, orig, 1), bag(LINK_RE, new, 1)),
            ("code", bag(CODE_RE, orig), bag(CODE_RE, new)),
            ("names", bag(name_re, nomath(orig), 1), bag(name_re, nomath(new), 1)),
            ("terms", bag(term_re, nomath(orig), 1, str.lower), bag(term_re, nomath(new), 1, str.lower)),
        ]:
            if a != b:
                lost, added = dict(a - b), dict(b - a)
                if name == "italics" and any(k.lower().replace("$", "") in term_set for k in {**lost, **added}):
                    name = "italic terms"
                why.append(f"{name} changed (lost {lost}, added {added})")
        return why

    return gate


# ---------------------------------------------------------------- export, model, merge

def export_units(src, opt):
    return [{"id": b.id, "section": b.section, "kind": b.ukind, "text": b.body} for b in split(src, opt) if b.kind == "U"]


def ask_model(units, opt, call=None):
    """Polish units in batches through the installed llmcall policy; returns [{"id", "text"}]."""
    if call is None:
        from llmcall import call as llm

        def call(prompt):
            r = llm(prompt, mode="judge", timeout=900)
            if not r or not r.text:
                raise RuntimeError("llmcall returned no text: " + str(getattr(r, "error", "") or ""))
            return r.text
    system = SYSTEM + ("\n\n" + opt["instructions"] if opt.get("instructions") else "")
    batches = [units[k:k + int(opt["batch"])] for k in range(0, len(units), int(opt["batch"]))]

    def one(batch):
        payload = [{"id": u["id"], "section": u["section"], "kind": u["kind"], "text": u["text"]} for u in batch]
        text = call(system + "\n\nUnits:\n" + json.dumps(payload, ensure_ascii=False, indent=1))
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        try:
            data = json.loads(text[text.index("{"): text.rindex("}") + 1])
        except ValueError:
            return []
        return [u for u in data.get("units", []) if isinstance(u, dict)]

    with ThreadPoolExecutor(max_workers=int(opt["workers"])) as ex:
        return [u for part in ex.map(one, batches) for u in part]


def _signature(blocks):
    return ([b.raw for b in blocks if b.kind == "P"],
            [(b.ukind, b.prefix, b.suffix, b.section) for b in blocks if b.kind == "U"],
            "".join(b.kind for b in blocks))


def merge(src, reply, opt):
    """Returns (output text or None, report dict). Output is None when the structure check fails."""
    blocks = split(src, opt)
    terms, names = load_terms(opt, src)
    gate = make_gate(terms, names, opt["ratio"])
    if isinstance(reply, dict):
        reply = reply.get("units", [])
    got, dup = {}, set()
    for r in reply:
        if isinstance(r, dict) and "id" in r:
            if r["id"] in got:
                dup.add(r["id"])
            got[r["id"]] = r.get("text")
    units = [b for b in blocks if b.kind == "U"]
    rows, counts = [], Counter()
    for b in units:
        orig = b.body
        if b.id in dup:
            st, why, new = "rejected", ["duplicate id in reply"], None
        elif b.id not in got:
            st, why, new = "rejected", ["missing from reply"], None
        else:
            new = got[b.id].strip() if isinstance(got[b.id], str) else got[b.id]
            why = gate(orig, new)
            st = "rejected" if why else ("unchanged" if new == orig else "changed")
        if st == "changed":
            b.body = new
        counts[st] += 1
        rows.append({"id": b.id, "section": b.section, "kind": b.ukind, "status": st, "reasons": why,
                     "original": orig, "polished": new})
    out = "".join(b.text() for b in blocks)
    s_prot, s_units, s_shape = _signature(split(src, opt))
    c_prot, c_units, c_shape = _signature(split(out, opt))
    problems = []
    if c_prot != s_prot:
        problems.append(f"protected blocks differ ({len(s_prot)} in source, {len(c_prot)} in output)")
    if c_units != s_units:
        problems.append(f"unit sequence differs ({len(s_units)} in source, {len(c_units)} in output)")
    if c_shape != s_shape:
        problems.append("block order differs")
    summary = {"units": len(units), **{k: counts.get(k, 0) for k in ("changed", "unchanged", "rejected")},
               "protected_blocks": len(s_prot), "unknown_ids_in_reply": sorted(set(got) - {b.id for b in units}),
               "structure_ok": not problems, "structure_problems": problems}
    return (None if problems else out), {"summary": summary, "units": rows}


def diff_markdown(report):
    """The changed units side by side, for the author to read before anything replaces the source."""
    parts = ["# Polish Diff\n", "Each changed unit, original first. Nothing replaces the source until the author has read this.\n"]
    for r in report["units"]:
        if r["status"] == "changed":
            parts.append(f"## {r['id']} ({r['section'] or 'front matter'}, {r['kind']})\n\n"
                         f"Original:\n\n> {r['original']}\n\nPolished:\n\n> {r['polished']}\n")
    return "\n".join(parts)
