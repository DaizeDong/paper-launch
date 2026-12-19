"""Everything that follows an arXiv ID: finding it, writing it into the author's outlets, the number
audit that must pass before a new version, the replacement upload, and the outreach drafts.

Functions return lists of actions as text; with apply=False nothing outside the work folder is
written. The paper source and the site post are the author's text: they are checked, never edited.
"""
import datetime
import hashlib
import html
import json
import re
import subprocess
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import copywriter
from adapters import AdapterError, wait

ABS = "https://arxiv.org/abs/"
ID = re.compile(r"\b(\d{4}\.\d{4,5})(v\d+)?\b")
ATOM = "{http://www.w3.org/2005/Atom}"


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


# ---------------- finding the ID ----------------
def api_lookup(title, author=""):
    """(id, version) of the arXiv entry whose title matches, from the public API; None when absent."""
    words = " AND ".join("ti:" + w for w in norm(title).split() if len(w) > 2)
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": words, "max_results": 20})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-launch"}), timeout=60) as r:
        feed = ET.fromstring(r.read())
    surname = norm(author).split()[-1] if author.strip() else ""
    for e in feed.iter(ATOM + "entry"):
        if norm(e.findtext(ATOM + "title")) != norm(title):
            continue
        names = " ".join(norm(a.findtext(ATOM + "name")) for a in e.iter(ATOM + "author"))
        if surname and surname not in names.split():
            continue
        m = ID.search(e.findtext(ATOM + "id") or "")
        if m:
            return m.group(1), int((m.group(2) or "v1")[1:])
    return None


def ensure_login(page):
    """Open arxiv.org/user; when the browser is logged out and ARXIV_USERNAME and ARXIV_PASSWORD are set
    (from the credential store, for example `credvault exec --env ARXIV_PASSWORD=cv://...`), log in."""
    page.goto("https://arxiv.org/user/")
    wait(3)
    if "Articles You Own" in page.inner_text("body"):
        return
    import os
    user, pw = os.environ.get("ARXIV_USERNAME"), os.environ.get("ARXIV_PASSWORD")
    if not (user and pw):
        raise AdapterError("arXiv is logged out in this browser; log in there, or set ARXIV_USERNAME and ARXIV_PASSWORD")
    page.goto("https://arxiv.org/login")
    wait(3)
    page.fill("#username", user)
    page.fill("#password", pw)
    page.locator("input[type=submit], button[type=submit]").first.click()
    wait(4)
    page.goto("https://arxiv.org/user/")
    wait(3)
    if "Articles You Own" not in page.inner_text("body"):
        raise AdapterError("arXiv login with ARXIV_USERNAME and ARXIV_PASSWORD did not reach the user page")


def account_rows(page):
    """Articles the logged-in account owns, read from arxiv.org/user: id, title and Replace link."""
    ensure_login(page)
    rows = page.evaluate("""() => [...document.querySelectorAll('tr')].map(tr => {
        const a = tr.querySelector('a[href*="/abs/"]'); if (!a) return null;
        const rep = [...tr.querySelectorAll('a')].find(x => /\\/replace$/.test(x.getAttribute('href') || ''));
        return {id: a.innerText.trim(), text: tr.innerText.replace(/\\s+/g, ' ').trim(), replace: rep ? rep.href : null};
    }).filter(Boolean)""")
    quota = re.search(r"You have (\d+) submissions? remaining[^.]*", page.inner_text("body"))
    # an unfinished replacement is resumed, never started twice (a second start costs a quota slot)
    pending = page.evaluate("""() => [...document.querySelectorAll('tr')].map(tr => {
        const m = tr.innerText.match(/Replacement of (\\d{4}\\.\\d{4,5})/);
        const res = [...tr.querySelectorAll('a')].find(x => /\\/resume$/.test(x.getAttribute('href') || ''));
        return m && res ? {id: m[1], resume: res.href} : null;
    }).filter(Boolean)""")
    for r in rows:
        r["resume"] = next((x["resume"] for x in pending if x["id"] == r["id"]), None)
    return rows, (quota.group(0) if quota else None)


def resolve_id(spec, settings, given=None):
    if given:
        return ID.search(given).group(1)
    if spec.get("arxiv_id"):
        return spec["arxiv_id"]
    found = api_lookup(spec["title"], (settings.get("author") or {}).get("name", ""))
    if not found:
        raise SystemExit("no arXiv entry with this title yet; pass the ID, or run arxiv-id --account once it is announced")
    return found[0]


# ---------------- the arXiv author field: names only ----------------
NAME = re.compile(r"^[^\W\d_]+(?:[ .'’-]+[^\W\d_]+)*\.?$")
MARKERS = re.compile(r"[\d*#^†‡§¶‖¹²³⁰-⁹]")
BRACKETS = re.compile(r"[()\[\]{}]")


def plain_names(text):
    """Author names from a free-text author line. Bracketed affiliations, LaTeX, footnote digits and
    symbols such as * and the dagger are dropped, then the line is split on commas, semicolons and "and"."""
    t = re.sub(r"\$[^$]*\$", " ", text or "")
    prev = None
    while prev != t:
        prev, t = t, re.sub(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}", " ", t)
    t = MARKERS.sub(" ", re.sub(r"\\[A-Za-z]+", " ", t))
    names = (re.sub(r"\s+", " ", x).strip(" ,") for x in re.split(r"[,;&]|\band\b", t))
    return [n for n in names if n]


def author_names(spec):
    """The author names: from the structured author_list, else readme.authors, else the authors line."""
    rows = spec.get("author_list") or (spec.get("readme") or {}).get("authors")
    if rows:
        return [n for a in rows for n in plain_names(a["name"])]
    return plain_names(spec.get("authors", ""))


def arxiv_authors(spec):
    """The arXiv Authors field: plain names joined by ', ', never affiliations or markers."""
    return ", ".join(author_names(spec))


def author_problems(text):
    """What in an author string is not a plain name: brackets, digits, footnote markers."""
    out = ["brackets (affiliations or footnote numbers)"] if BRACKETS.search(text or "") else []
    for n in re.split(r",|\band\b", text or ""):
        n = n.strip()
        if n and not BRACKETS.search(n) and not NAME.match(n):
            out.append(f"not a plain name: {n!r}")
    return out


def live_authors(arxiv_id):
    """The author text the abs page prints, as plain text; None when the page has no author line."""
    req = urllib.request.Request(ABS + arxiv_id, headers={"User-Agent": "paper-launch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        page = r.read().decode("utf-8", "replace")
    m = re.search(r'<div class="authors">(.*?)</div>', page, re.S)
    if not m:
        return None
    t = re.sub(r'<span class="descriptor">.*?</span>|<[^>]+>', "", m.group(1))
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def live_author_report(arxiv_id):
    """One line on the live listing's author field, naming the fix when it is not names only."""
    try:
        live = live_authors(arxiv_id)
    except Exception as e:
        return f"arXiv authors: could not read {ABS}{arxiv_id} ({type(e).__name__})"
    if live is None:
        return f"arXiv authors: no author line on {ABS}{arxiv_id}"
    bad = author_problems(live)
    if not bad:
        return "arXiv authors: names only"
    return (f"arXiv authors PROBLEM on {ABS}{arxiv_id}: {live!r} has {'; '.join(bad)}; "
            "the next arxiv-replace --apply sets the field to names only")


# ---------------- writing the ID into the author's outlets ----------------
def badge(arxiv_id):
    return f"[![arXiv](https://img.shields.io/badge/arXiv-{arxiv_id}-b31b1b.svg)]({ABS}{arxiv_id})"


def add_badge(text, arxiv_id):
    """Put the arXiv badge first on the README's badge line, or on its own line under the H1."""
    if ABS + arxiv_id in text:
        return text
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if "img.shields.io" in l:
            lines[i] = badge(arxiv_id) + " " + l.lstrip()
            return "\n".join(lines)
    for i, l in enumerate(lines):
        if l.startswith("# "):
            return "\n".join(lines[:i + 1] + ["", badge(arxiv_id)] + lines[i + 1:])
    return badge(arxiv_id) + "\n\n" + text


def primary_class(arxiv_id):
    """The entry's primary category (such as cs.LG) from the public API; None when it cannot be read."""
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": arxiv_id})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-launch"}), timeout=60) as r:
            el = ET.fromstring(r.read()).find(f"{ATOM}entry/{{http://arxiv.org/schemas/atom}}primary_category")
        return el.get("term") if el is not None else None
    except Exception:
        return None


def fix_bibtex(text, arxiv_id, primary=None):
    """Give each BibTeX entry the arXiv fields it lacks: eprint, archivePrefix, primaryClass (when known)
    and, when it names no venue, journal. A field is judged by its key, not by the ID appearing in a URL."""
    def entry(m):
        body = m.group(0)
        has = lambda k: re.search(rf"(?im)^\s*{k}\s*=", body)
        add = [] if has("eprint") else [f"eprint = {{{arxiv_id}}}"]
        add += [] if has("archivePrefix") else ["archivePrefix = {arXiv}"]
        add += [f"primaryClass = {{{primary}}}"] if primary and not has("primaryClass") else []
        if not (has("journal") or has("booktitle")):
            add.insert(0, f"journal = {{arXiv preprint arXiv:{arxiv_id}}}")
        if not add:
            return body
        head, close = body.rstrip()[:-1].rstrip().rstrip(","), "\n}"
        indent = re.search(r"\n(\s+)\w+\s*=", body)
        ind = indent.group(1) if indent else "  "
        fields = re.findall(r"\n\s+(\w+)( *)=", body)
        if any(len(sp) > 1 for _, sp in fields):  # keys padded to one column: keep that column
            width = max(len(k) for k in [k for k, _ in fields] + [a.split(" = ")[0] for a in add])
            add = [k.ljust(width) + " = " + v for k, v in (a.split(" = ", 1) for a in add)]
            head = re.sub(r"(\n\s+)(\w+) *=", lambda f: f.group(1) + f.group(2).ljust(width) + " =", head)
        return head + ",\n" + ",\n".join(ind + a for a in add) + close
    return re.sub(r"@\w+\{[^@`]*?\n\}", entry, text)


def fix_cff(text, arxiv_id):
    if arxiv_id in text:
        return text
    items = (f'  - type: url\n    value: "{ABS}{arxiv_id}"\n    description: arXiv abstract page\n'
             f"  - type: doi\n    value: 10.48550/arXiv.{arxiv_id}\n    description: arXiv DOI\n")
    if re.search(r"(?m)^identifiers:\s*$", text):
        text = re.sub(r"(?m)^identifiers:\s*\n", lambda m: m.group(0) + items, text, count=1)
    else:
        text = text.rstrip("\n") + "\nidentifiers:\n" + items
    if not re.search(r"(?m)^doi:", text):
        text = text.rstrip("\n") + f"\ndoi: 10.48550/arXiv.{arxiv_id}\n"
    return text


def card_with_arxiv(text, arxiv_id, primary=None):
    """A Hugging Face card with an arxiv:<id> tag, the arXiv link and the ID in its BibTeX."""
    tag = f"arxiv:{arxiv_id}"
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if m and tag not in m.group(1):
        fm = m.group(1)
        if re.search(r"(?m)^tags:\s*$", fm):
            fm = re.sub(r"(?m)^tags:\s*\n", lambda t: t.group(0) + f"- {tag}\n", fm, count=1)
        elif re.search(r"(?m)^tags:\s*\[", fm):
            fm = re.sub(r"(?m)^tags:\s*\[", f"tags: [{tag}, ", fm, count=1)
        else:
            fm += f"\ntags:\n- {tag}"
        text = f"---\n{fm}\n---\n" + text[m.end():]
    elif not m:
        text = f"---\ntags:\n- {tag}\n---\n" + text
    body_start = re.match(r"---\n.*?\n---\n", text, re.S).end()
    body = add_badge(text[body_start:], arxiv_id)
    return text[:body_start] + fix_bibtex(body, arxiv_id, primary)


def hf_repo(url):
    m = re.match(r"https://huggingface\.co/(datasets/)?([^/]+/[^/?#]+)", url or "")
    return (m.group(2), "dataset" if m.group(1) else "model") if m else None


def outlets_step(spec, settings, arxiv_id, work, apply):
    acts, work = [], Path(work)
    url = ABS + arxiv_id
    primary = spec.get("arxiv_primary_class") or primary_class(arxiv_id)
    # paper source: the author's text, checked only
    paper = Path(spec["paper"]).read_text(encoding="utf-8")
    acts.append("paper source: links arXiv" if arxiv_id in paper else "paper source: no arXiv link; add one in the source and rebuild")
    # code repository
    gh = dict(settings.get("github") or {}, **spec.get("github", {}))
    clone = Path(gh["clone_path"]).expanduser() if gh.get("clone_path") else None
    if clone and (clone / ".git").exists():
        touched = []
        for name, fix in (("README.md", lambda t: fix_bibtex(add_badge(t, arxiv_id), arxiv_id, primary)), ("CITATION.cff", lambda t: fix_cff(t, arxiv_id))):
            f = clone / name
            if not f.exists():
                acts.append(f"code {name}: missing")
                continue
            old = f.read_text(encoding="utf-8")
            new = fix(old)
            acts.append(f"code {name}: " + ("has the arXiv ID" if new == old else "add arXiv badge, BibTeX and identifiers"))
            if apply and new != old:
                f.write_text(new, encoding="utf-8", newline="\n")
                touched.append(name)
        if apply and touched:
            from outlets import git_push
            acts.append("code push: " + git_push(clone, f"Add arXiv {arxiv_id} links and citation", touched))
    else:
        acts.append("code repository: no clone_path; skipped")
    # Hugging Face model and dataset cards
    for key in ("model", "data"):
        rr = hf_repo(spec.get("links", {}).get(key))
        if not rr:
            continue
        acts += hf_card(rr[0], rr[1], arxiv_id, work, apply, primary)
    # personal site
    site = settings.get("site") or {}
    repo = Path(site["repo_path"]).expanduser() if site.get("repo_path") else None
    if repo and (repo / ".git").exists():
        acts += site_arxiv(repo, site, spec, arxiv_id, url, apply)
    else:
        acts.append("site: no repo_path clone; skipped")
    return acts


def hf_card(repo_id, kind, arxiv_id, work, apply, primary=None):
    from huggingface_hub import HfApi, hf_hub_download
    try:
        path = hf_hub_download(repo_id, "README.md", repo_type=kind, local_dir=str(Path(work) / "hf" / repo_id.replace("/", "__")))
    except Exception as e:
        return [f"hf {kind} {repo_id}: card not readable ({str(e)[:120]})"]
    old = Path(path).read_text(encoding="utf-8")
    new = card_with_arxiv(old, arxiv_id, primary)
    if new == old:
        return [f"hf {kind} {repo_id}: has the arxiv tag and link"]
    acts = [f"hf {kind} {repo_id}: add arxiv:{arxiv_id} tag, badge and BibTeX ID"]
    if apply:
        Path(path).write_text(new, encoding="utf-8", newline="\n")
        HfApi().upload_file(path_or_fileobj=path, path_in_repo="README.md", repo_id=repo_id, repo_type=kind,
                            commit_message=f"Add arXiv {arxiv_id}")
        acts.append(f"hf {kind} {repo_id}: card uploaded")
    return acts


def site_arxiv(repo, site, spec, arxiv_id, url, apply):
    from outlets import git_push
    acts, touched = [], []
    page = spec["links"].get("paper", "")
    rel = page.replace(site["base_url"].rstrip("/"), "") if site.get("base_url") else page
    news = repo / site.get("news_file", "_data/news.yml")
    if news.exists():
        text = news.read_text(encoding="utf-8")
        lines, hit = text.split("\n"), False
        for i, l in enumerate(lines):
            if page and (page in l or (rel and rel in l)):
                hit = True
                if url not in l:
                    lines[i] = re.sub(r'"\s*$', f' [arXiv]({url})"', l) if l.rstrip().endswith('"') else l + f" [arXiv]({url})"
        new = "\n".join(lines)
        acts.append("site news: " + ("no item for this paper" if not hit else "has arXiv" if new == text else "append arXiv link"))
        if apply and new != text:
            news.write_text(new, encoding="utf-8", newline="\n")
            touched.append(str(news.relative_to(repo)))
    pub = spec.get("site_publication") or {}
    if pub.get("file") and (repo / pub["file"]).exists():
        f = repo / pub["file"]
        text = f.read_text(encoding="utf-8")
        i = text.find(spec["title"])
        nxt = text.find("\n- ", i) if i >= 0 else -1
        block = text[i:nxt if nxt > 0 else len(text)] if i >= 0 else ""
        if i < 0:
            acts.append("site publications: entry not found")
        elif arxiv_id in block:
            acts.append("site publications: has arXiv")
        elif pub.get("arxiv_lines"):
            eol = text.find("\n", i)
            ind = re.match(r"\s*", text[text.rfind("\n", 0, i) + 1:]).group(0).replace("-", " ")
            ins = "".join("\n" + ind + l.format(id=arxiv_id, url=url) for l in pub["arxiv_lines"])
            acts.append("site publications: add " + ", ".join(l.split(":")[0].strip() for l in pub["arxiv_lines"]))
            if apply:
                f.write_text(text[:eol] + ins + text[eol:], encoding="utf-8", newline="\n")
                touched.append(pub["file"])
        else:
            acts.append("site publications: no arXiv in the entry; set site_publication.arxiv_lines or add it by hand")
    checks = list(spec.get("site_arxiv_files", []))
    if spec.get("site_post"):
        checks.append(str(Path(site.get("posts_dir", "_posts")) / Path(spec["site_post"]).name))
    for rel_path in checks:
        f = repo / rel_path
        if f.exists():
            acts.append(f"site {rel_path}: " + ("has arXiv" if arxiv_id in f.read_text(encoding="utf-8") else "no arXiv link; add it in its source"))
    if apply and touched:
        acts.append("site push: " + git_push(repo, f"Add arXiv {arxiv_id}", touched))
    return acts


# ---------------- number audit ----------------
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
ITEMS = r"(\d+(?:\.\d+)*)((?:\s*(?:,|and|,\s*and|–|-|to)\s*\d+(?:\.\d+)*)*)"
REFS = re.compile(r"\b(Figures?|Fig\.|Tables?|Sections?|§)\s*" + ITEMS)
DEFS = {"Figure": re.compile(r"(?m)^(?:\*\*|_|<figcaption>)?\s*Figure (\d+)[.:]"),
        "Table": re.compile(r"(?m)^(?:\*\*|_|<figcaption>|<caption>)?\s*Table (\d+)[.:]"),
        "Section": re.compile(r"(?m)^#{1,4}\s+(\d+(?:\.\d+)*)\.?\s")}
KIND = {"Figure": "Figure", "Figures": "Figure", "Fig.": "Figure", "Table": "Table", "Tables": "Table",
        "Section": "Section", "Sections": "Section", "§": "Section"}


def strip_code(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    return re.sub(r"```.*?```", " ", text, flags=re.S)


def crossrefs(md):
    out = []
    defined = {k: {m.group(1) for m in r.finditer(md)} for k, r in DEFS.items()}
    for k in ("Figure", "Table"):
        nums = sorted(int(n) for n in defined[k])
        if nums and nums != list(range(1, len(nums) + 1)):
            out.append(f"{k} numbers are not 1..{len(nums)}: {nums}")
    for m in REFS.finditer(md):
        kind = KIND[m.group(1)]
        if not defined[kind]:
            continue  # this source does not number that kind; nothing to hold references to
        for n in [m.group(2)] + re.findall(r"\d+(?:\.\d+)*", m.group(3) or ""):
            if n not in defined[kind] and n.split(".")[0] not in defined[kind]:
                out.append(f"{m.group(0).strip()}: {kind} {n} is not defined")
    heads = re.findall(r"(?m)^#{1,4}\s+(?:Appendix\s+)?([A-Z])[.:\s]", md) if re.search(r"(?mi)^#{1,4}.*appendi", md) else []
    for m in re.finditer(r"\bAppendix(?:es)?\s+([A-Z])\b|\bthe appendix\b", md):
        if not heads or (m.group(1) and m.group(1) not in heads):
            out.append(f"{m.group(0)}: no such appendix in the paper")
    return sorted(set(out))


def counts(texts, declared):
    """Every '<n> <noun phrase>' in the texts must state the declared count."""
    out = []
    for phrase, n in declared.items():
        pat = re.compile(r"\b(\d+|" + "|".join(WORDS) + r")[\s-]+" + re.escape(phrase) + r"\b", re.I)
        for name, text in texts.items():
            for ln, line in enumerate(text.split("\n"), 1):
                for m in pat.finditer(line):
                    v = m.group(1).lower()
                    if (WORDS.get(v) if v in WORDS else int(v)) != n:
                        out.append(f"{name}:{ln}: '{m.group(0)}' but {phrase} = {n}")
    return out


def new_numbers(paper, text):
    def nums(t):
        t = re.sub(r"<[^>]+>|\d{4}-\d{2}-\d{2}|\b\d{4}\.\d{4,5}(v\d+)?\b|\bv\d+(\.\d+)*\b", " ", strip_code(t))
        return {n for n in copywriter.numbers(t) if not re.fullmatch(r"(19|20)\d\d", n)}
    return sorted(nums(text) - nums(paper), key=lambda s: (len(s), s))


def fingerprint(paths):
    h = hashlib.sha256()
    for p in sorted(set(map(str, paths))):
        h.update(p.encode() + b"\0" + (Path(p).read_bytes() if Path(p).exists() else b"<missing>"))
    return h.hexdigest()


def audit_files(spec):
    a = spec.get("audit") or {}
    return [spec["paper"]] + list(a.get("sources", [])) + list(a.get("outputs", []))


def audit(spec):
    """Run the declared result checks, then cross-references, declared counts, and numbers in outputs."""
    a = spec.get("audit") or {}
    rep = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "commands": [], "problems": []}
    for c in a.get("commands", []):
        r = subprocess.run(c["cmd"], cwd=c.get("cwd"), capture_output=True, text=True, encoding="utf-8", errors="replace")
        rep["commands"].append({"cmd": " ".join(c["cmd"]), "code": r.returncode, "tail": (r.stdout + r.stderr)[-600:]})
        if r.returncode:
            rep["problems"].append(f"check failed ({r.returncode}): {' '.join(c['cmd'])}")
    paper = Path(spec["paper"]).read_text(encoding="utf-8")
    rep["problems"] += ["cross-ref: " + p for p in crossrefs(paper)]
    texts = {"paper": paper, "summary": spec.get("summary", ""), "repo_description": spec.get("repo_description", ""),
             "news_text": spec.get("news_text", "")}
    for p in a.get("outputs", []):
        if Path(p).exists():
            texts[Path(p).name] = Path(p).read_text(encoding="utf-8")
        else:
            rep["problems"].append(f"output missing: {p}")
    rep["problems"] += ["count: " + p for p in counts(texts, a.get("counts", {}))]
    rep["arxiv_authors"] = arxiv_authors(spec)
    rep["problems"] += ["arXiv authors: " + p for p in author_problems(rep["arxiv_authors"])]
    for name, text in texts.items():
        if name != "paper":
            extra = new_numbers(paper, text)
            if extra:
                rep["problems"].append(f"numbers in {name} not in the paper: {', '.join(extra[:30])}")
    rep["ok"] = not rep["problems"]
    rep["fingerprint"] = fingerprint(audit_files(spec))
    return rep


def audit_gate(spec, work):
    p = Path(work) / "audit.json"
    if not p.exists():
        return "no audit yet; run audit first"
    rep = json.loads(p.read_text(encoding="utf-8"))
    if rep["fingerprint"] != fingerprint(audit_files(spec)):
        return "the paper or an audited file changed after the audit; run audit again"
    if not rep["ok"] and not rep.get("accepted"):
        return "the audit has problems; fix them, or rerun audit --accept-flagged after reading each one"
    return None


# ---------------- replacement ----------------
SOURCE_EXT = {".tex", ".bib", ".bbl", ".sty", ".cls", ".bst", ".pdf", ".png", ".jpg", ".jpeg", ".eps", ".ps"}


def tex_inputs(src):
    """Names that the folder's .tex files \\input or \\include, without the .tex suffix."""
    used = set()
    for f in Path(src).rglob("*.tex"):
        for m in re.finditer(r"(?m)^[^%\n]*?\\(?:input|include)\{([^}]+)\}", f.read_text(encoding="utf-8", errors="replace")):
            used.add(re.sub(r"\.tex$", "", m.group(1).strip()))
    return used


def zip_source(src, dst, exclude=()):
    """Zip the TeX source folder for arXiv: source and figure files only, never build products,
    and no empty .tex file that nothing inputs (a stale part the build left behind)."""
    src = Path(src)
    names, used = [], tex_inputs(src)
    tex = " ".join(f.read_text(encoding="utf-8", errors="replace") for f in src.rglob("*.tex"))
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            rel = f.relative_to(src).as_posix()
            compiled = f.suffix.lower() == ".pdf" and f.with_suffix(".tex").exists()  # the build's own PDF
            unused_empty = (f.suffix.lower() == ".tex" and f.is_file() and rel[:-4] not in used
                            and not f.read_text(encoding="utf-8", errors="replace").strip())
            # an image no .tex names (page renders, previews) is not source; arXiv's Check Files rejects such a package
            unused_image = (f.suffix.lower() in (".png", ".jpg", ".jpeg", ".pdf", ".eps") and not compiled
                            and not re.search(r"(?<![\w-])" + re.escape(f.stem) + r"(?![\w-])", tex))  # \graphicspath may drop the folder
            if (not f.is_file() or f.suffix.lower() not in SOURCE_EXT or compiled or unused_empty or unused_image
                    or any(re.search(x, rel) for x in exclude)):
                continue
            z.write(f, rel)
            names.append(rel)
    return names


def build_package(spec, work):
    """Run the build, then zip the source (or take the given zip) and check it is newer than everything it comes from."""
    a = spec.get("arxiv") or {}
    acts = []
    for c in a.get("build", []):
        r = subprocess.run(c["cmd"], cwd=c.get("cwd"), capture_output=True, text=True, encoding="utf-8", errors="replace")
        acts.append(f"build ({r.returncode}): {' '.join(c['cmd'])}")
        if r.returncode:
            raise SystemExit(f"build failed: {' '.join(c['cmd'])}\n{(r.stdout + r.stderr)[-1500:]}")
    if a.get("source_dir"):
        pkg = Path(work) / "arxiv_source.zip"
        names = zip_source(a["source_dir"], pkg, a.get("exclude", []))
        src_files = [Path(a["source_dir"]) / n for n in names]
    elif a.get("package") and Path(a["package"]).exists():
        pkg = Path(a["package"])
        with zipfile.ZipFile(pkg) as z:
            names = z.namelist()
        src_files = [pkg]
    else:
        raise SystemExit("launch.json arxiv needs source_dir (a TeX folder to zip) or package (an existing zip)")
    acts.append(f"package: {pkg}, {pkg.stat().st_size // 1024} KB, {len(names)} files")
    if not any(n.endswith(".tex") for n in names):
        acts.append("package: no .tex file; arXiv may refuse a PDF-only replacement of a TeX submission")
    for n in names:
        f = Path(a["source_dir"]) / n if a.get("source_dir") else None
        if f and f.suffix == ".tex" and not f.read_text(encoding="utf-8", errors="replace").strip():
            acts.append(f"package: {n} is empty; drop it and its \\input if it is no longer used")
    newest = max([Path(p) for p in a.get("fresh_after", [spec["paper"]])], key=lambda p: p.stat().st_mtime if p.exists() else 0)
    if newest.exists() and newest.stat().st_mtime > max(f.stat().st_mtime for f in src_files if f.suffix == ".tex" or f == pkg):
        raise SystemExit(f"the package is older than {newest}; rebuild it")
    if a.get("pdf"):  # latexmk skips an unchanged source, so the PDF's age says nothing; only its presence is checked
        acts.append(f"pdf: {a['pdf']}" if Path(a["pdf"]).exists() else f"pdf: {a['pdf']} missing; the build did not produce it")
    return pkg, acts


def visible(page, pattern):
    """The first visible button whose whole label matches pattern."""
    # arXiv's Process page continues through a link styled as a button; the step bar's links
    # (rbutton, rsbutton) share the step names and are never candidates
    cands = page.locator("button, input[type=submit], input[type=button], a[role=button], a.sub-process-button")
    for i in range(cands.count()):
        el = cands.nth(i)
        try:
            if not el.is_visible():
                continue
            label = (el.inner_text() or el.get_attribute("value") or "").strip()
        except Exception:
            continue
        if re.fullmatch(pattern, label, re.I):
            return el
    return None


AGREEMENT_BOXES = ("userinfo", "agree_terms_conditions")  # certify contact information; accept the Submission Agreement


def pdf_pages(path):
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)
    except Exception:
        return "?"


def paper_abstract(md):
    """The abstract of a Markdown paper as arXiv plain text: the lines after an "Abstract" heading or
    bold line, up to the next blank line that follows text, with emphasis and link markup removed."""
    lines, out, on = md.split("\n"), [], False
    for ln in lines:
        t = ln.strip()
        if not on:
            on = bool(re.fullmatch(r"(#{1,4}\s*|\*\*)Abstract(\*\*)?[.:]?", t, re.I))
            continue
        if not t or t.startswith("<") or t.startswith("#"):
            if out:
                break
            continue
        out.append(t)
    text = " ".join(out)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*|\*|__", "", text)
    return text.strip() or None


def replace(page, replace_url, pkg, comments, submit, agree=False, preview_dir=".", abstract=None, authors=None):
    """Walk arXiv's replacement steps with the new source; stop before Submit Article unless submit.
    The Start page's certification and agreement boxes are ticked only with agree (the author's own
    statement); otherwise the walk stops there and names them. arXiv shows Submit Article only after
    the compiled PDF is viewed, so the walk downloads it to preview_dir and reports its page count.
    comments, abstract and authors replace the metadata fields when given; None keeps what arXiv has.
    The authors field is set on the Metadata step (the page with the abstract box), so a replacement
    also repairs an old field that carried affiliations."""
    page.on("dialog", lambda d: d.accept())
    page.goto(replace_url)
    wait(4)
    uploaded, steps, seen, preview = False, [], {}, None
    for _ in range(20):
        body = page.inner_text("body")
        unticked = [n for n in AGREEMENT_BOXES
                    if page.locator(f"input[type=checkbox][name={n}]").count()
                    and not page.locator(f"input[type=checkbox][name={n}]").first.is_checked()]
        if unticked and not agree:
            raise AdapterError(f"the Start page at {page.url} needs the author's certification and agreement "
                               f"({', '.join(unticked)}); rerun with --agree to state them, or tick them by hand")
        for n in unticked:
            box = page.locator(f"input[type=checkbox][name={n}]").first
            box.click()  # the agreement box opens the agreement in a modal that must be scrolled and accepted
            wait(2)
            if not box.is_checked():
                # the Accept button stays disabled until the agreement is scrolled to its end and a scroll event fires
                page.evaluate("""() => document.querySelectorAll('.modal__content, [role=dialog], .modal *').forEach(e => {
                    if (e.scrollHeight > e.clientHeight + 20) { e.scrollTop = e.scrollHeight; e.dispatchEvent(new Event('scroll')); } })""")
                acc = page.get_by_role("button", name=re.compile(r"Accept and return to Submission|Accept|I Agree")).locator("visible=true").first
                for _ in range(10):
                    wait(0.5)
                    if acc.count() and acc.is_enabled():
                        acc.click()
                        wait(2)
                        break
            if not box.is_checked():
                raise AdapterError(f"could not tick {n} at {page.url}; tick it by hand")
            steps.append(f"ticked {n} (--agree)")
        if page.url.rstrip("/").endswith("/start"):
            # the Start page saves its boxes only through Continue; jumping to Add Files from here loops back
            page.locator("input[type=submit][value=Continue], button:has-text('Continue')").first.click()
            wait(4)
            steps.append("Start: Continue")
            continue
        add_files = page.locator('a.rbutton[href$="/addfiles"]')
        if not uploaded and not page.locator("input[type=file]").count() and add_files.count():
            # a resumed submission opens at its last step; go back so this package replaces what is there
            page.goto(add_files.first.get_attribute("href"))
            wait(4)
            steps.append("back to Add Files")
            continue
        view = page.locator('a[href$="/view"]')
        if uploaded and preview is None and "/preview" in page.url and view.count():
            r = page.context.request.get(urllib.parse.urljoin(page.url, view.first.get_attribute("href")))
            preview = Path(preview_dir) / "arxiv_preview.pdf"
            preview.write_bytes(r.body())
            steps.append(f"viewed the compiled PDF: {preview}, {pdf_pages(preview)} pages")
            page.reload()  # arXiv records the view and shows the submit button after a reload
            wait(4)
            continue
        final = visible(page, r"Submit( Article)?") if "/preview" in page.url else None  # the label is now "Submit"
        if final and uploaded:
            if not submit:
                return steps + [f"stopped before Submit Article at {page.url}; check the preview there"]
            sub = re.search(r"/submit/(\d+)/", page.url)
            final.click()
            wait(6)
            # the preview page itself says "Unsubmitted articles are retained", so the proof is the user page row
            page.goto("https://arxiv.org/user/")
            wait(3)
            row = page.evaluate("n => [...document.querySelectorAll('tr')].map(tr => tr.innerText).find(t => t.includes('submit/' + n)) || ''",
                                sub.group(1) if sub else "")
            if not sub or not re.search(r"\bsubmitted\b", row, re.I):
                raise AdapterError(f"Submit clicked but the user page does not list submit/{sub.group(1) if sub else '?'} as submitted; check it")
            return steps + [f"submitted as submit/{sub.group(1)}"]
        fin = page.locator("input[type=file]")
        if not uploaded and fin.count():
            delete_all = visible(page, r"Delete All")
            if delete_all:
                delete_all.click()
                wait(3)
                if (b := visible(page, r"Confirm|Yes|Delete")):
                    b.click()
                    wait(3)
                fin = page.locator("input[type=file]")
            fin.first.set_input_files(str(pkg))
            up = visible(page, r"Upload( Files?)?")
            if up:
                up.click()
            wait(8)
            uploaded = True
            steps.append("uploaded " + pkg.name)
            continue
        box = page.locator("textarea[name*=comment i], input[name*=comment i]")
        if comments is not None and box.count() and box.first.is_visible() and box.first.input_value() != comments:
            box.first.fill(comments)
            steps.append("comments set")
        abox = page.locator("textarea[name=abstract]")
        if abstract is not None and abox.count() and abox.first.is_visible() and abox.first.input_value() != abstract:
            abox.first.fill(abstract)
            steps.append("abstract set")
        if authors is not None and abox.count() and abox.first.is_visible():
            fld = page.locator("textarea[name*=author i], input[type=text][name*=author i], input:not([type])[name*=author i]")
            if not fld.count() or not fld.first.is_visible():
                raise AdapterError(f"no Authors field on the Metadata step at {page.url}; set it by hand to: {authors}")
            if fld.first.input_value() != authors:
                fld.first.fill(authors)
                steps.append("authors set: " + authors)
        for pat in (r"Replace", r"Check Files", r"Accept and Continue", r"Confirm", r"Process", r"Save and Continue", r"Continue", r"Next"):
            b = visible(page, pat)
            if b:
                if pat == "Replace" and uploaded:
                    continue
                key = (page.url.split("?")[0], pat)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 2:  # the same button on the same page again: the page refuses to advance
                    err = re.findall(r"[^.\n]*(?:must|required|error|invalid)[^.\n]*", body, re.I)
                    raise AdapterError(f"{pat} does not advance at {page.url}: " + " | ".join(e.strip() for e in err[:3]))
                b.click()
                wait(6)
                steps.append(pat)
                break
        else:
            raise AdapterError(f"unknown arXiv step at {page.url}: " + re.sub(r"\s+", " ", body)[:300])
    raise AdapterError(f"no preview after 20 steps; stopped at {page.url}")


# ---------------- outreach drafts ----------------
def drafts(spec, arxiv_id, posted_urls):
    title, links = spec["title"], spec.get("links", {})
    url = ABS + arxiv_id
    code = links.get("code", "")
    out = {
        "hf_daily_papers": f"Open https://huggingface.co/papers/{arxiv_id}; if the page is empty, submit {arxiv_id} at "
                           "https://huggingface.co/papers/submit, then claim authorship on the paper page so it links your profile, model and dataset.",
        "alphaxiv": f"Open https://www.alphaxiv.org/abs/{arxiv_id} and claim the paper as an author; pin a short author comment with the code link.",
        "arxiv_code_link": f"On https://arxiv.org/user/ use Link code & data for {arxiv_id} to point at {code or 'the code repository'}.",
        "scholar": f"Google Scholar merges the site page and arXiv once the page carries citation_arxiv_id = {arxiv_id}; geo checks it.",
        "awesome_list_line": f"- [{title}]({url})" + (f" [[code]]({code})" if code else ""),
    }
    for lst in spec.get("awesome_lists", []):
        out[f"pr {lst['repo']}"] = (f"title: Add \"{title}\"\nsection: {lst.get('section', '(pick the closest)')}\n"
                                    f"line: {out['awesome_list_line']}\nbody: Adds our arXiv paper {arxiv_id} with code. One line, in the list's format.")
    for plat in ("x", "reddit", "linkedin", "hn"):
        if plat in posted_urls or plat in ("x", "reddit"):
            where = posted_urls.get(plat, f"your {plat} launch post (not in the launch log)")
            out[f"reply {plat}"] = f"under {where}:\nThe full report is now on arXiv: {url}" + (f"\nCode: {code}" if code else "")
    return out
