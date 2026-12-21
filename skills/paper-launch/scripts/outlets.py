"""The author's own outlets: the personal site and the paper's GitHub repository.

Every function returns a list of actions as text. With apply=False nothing is written; with
apply=True the files are edited, committed and pushed. The README follows one short shape (header
with badges and authors, Introduction, News, Installation, Quickstart, optional Trained Predictors
and Measure a New Model, Citation, License); detail tables go to docs/REPRODUCE.md. An existing
README is only checked against that shape unless launch.json asks for the generated one.
"""
import datetime
import json
import re
import shutil
import subprocess
import urllib.parse
from pathlib import Path



def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True, encoding="utf-8")


def git_push(repo, message, paths):
    run(["git", "add", "--", *paths], cwd=repo)
    if not run(["git", "diff", "--cached", "--quiet"], cwd=repo, check=False).returncode:
        return "nothing to commit"
    run(["git", "commit", "-q", "-m", message], cwd=repo)
    run(["git", "push", "-q"], cwd=repo)
    return run(["git", "log", "-1", "--format=%h"], cwd=repo).stdout.strip()


# ---------------- personal site ----------------
def with_link_cards(text, spec):
    """Give a site post the front matter its layout draws: a links map (arxiv, or pdf when there is no
    arXiv ID, so the layout shows one Paper button; then code, model, data; launch.json site_links keeps
    a subset) and the paper's own BibTeX from launch.json bibtex. A key the post already has stays as written."""
    if not text.startswith("---\n"):
        return text
    head = text.split("\n---", 2)[0]
    add = ""
    if not re.search(r"(?m)^links:", head):
        L = spec.get("links") or {}
        have = {"arxiv": f"https://arxiv.org/abs/{spec['arxiv_id']}" if spec.get("arxiv_id") else None,
                "pdf": None if spec.get("arxiv_id") else L.get("pdf"),
                "code": L.get("code"), "model": L.get("model"), "data": L.get("data")}
        keep = spec.get("site_links") or list(have)
        rows = [f"  {k}: {have[k]}" for k in have if have[k] and (k in keep or (k == "pdf" and "arxiv" in keep))]
        add += ("\nlinks:\n" + "\n".join(rows)) if rows else ""
    if spec.get("bibtex") and not re.search(r"(?m)^bibtex:", head):
        add += "\nbibtex: |\n" + "\n".join("  " + l for l in spec["bibtex"].strip().splitlines())
    if not add:
        return text
    end = text.index("\n---", 4)
    return text[:end] + add + text[end:]


def site_step(site, spec, launch, apply):
    acts = []
    repo = Path(site["repo_path"]).expanduser() if site.get("repo_path") else None
    if not repo or not (repo / ".git").exists():
        return ["site: no repo_path clone; skipped"]
    url = spec["links"].get("paper", "")
    touched = []
    news = repo / site.get("news_file", "_data/news.yml")
    if news.exists():
        text = news.read_text(encoding="utf-8")
        rel_url = url.replace(site["base_url"].rstrip("/"), "")
        if url and (url in text or (rel_url and rel_url in text)):
            acts.append("news: already lists this paper")
        else:
            date = spec.get("date", datetime.date.today().isoformat())[:7].replace("-", ".")
            rel = url.replace(site["base_url"].rstrip("/"), "") or url
            line = spec.get("news_text") or f"New paper: [{spec['title']}]({rel})."
            item = f'- date: "{date}"\n  text: "{line.replace(chr(34), chr(92) + chr(34))}"\n'
            head = re.match(r"((?:#.*\n)*)", text).group(1)
            acts.append(f"news: add {date} item")
            if apply:
                news.write_text(head + item + text[len(head):], encoding="utf-8", newline="\n")
                touched.append(str(news.relative_to(repo)))
    else:
        acts.append(f"news: {news.name} not found; skipped")
    post = spec.get("site_post")
    if post:
        src = Path(post).expanduser()
        dst = repo / site.get("posts_dir", "_posts") / src.name
        acts.append(f"post: stage {src.name}")
        if apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(with_link_cards(src.read_text(encoding="utf-8"), spec), encoding="utf-8", newline="\n")
            touched.append(str(dst.relative_to(repo)))
            img_dir = repo / site.get("images_dir", "images") / launch
            for f in spec.get("figures", []):
                for key in ("file", "png"):
                    if f.get(key) and Path(f[key]).exists():
                        img_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f[key], img_dir / Path(f[key]).name)
            if img_dir.exists():
                touched.append(str(img_dir.relative_to(repo)))
    pub = spec.get("site_publication")
    if pub:
        f = repo / pub["file"]
        text = f.read_text(encoding="utf-8") if f.exists() else ""
        if spec["title"] in text:
            acts.append("publications: already listed")
        else:
            acts.append(f"publications: add entry to {pub['file']}")
            if apply:
                f.write_text(pub["entry"].rstrip() + "\n" + text, encoding="utf-8", newline="\n")
                touched.append(pub["file"])
    if apply and touched:
        acts.append("site push: " + git_push(repo, f"Add {spec.get('short_title', spec['title'])[:50]}", touched))
    return acts


# ---------------- GitHub repository ----------------
SECTIONS = ["Introduction", "News", "Installation", "Quickstart", "Citation", "License"]
MAX_LINES = 130


def badge(label, message, color, url):
    q = lambda s: urllib.parse.quote(s.replace("-", "--").replace("_", "__"))
    return f"[![{label}](https://img.shields.io/badge/{q(label)}-{q(message)}-{color}.svg)]({url})"


def links_block(spec):
    """The README header's badges: flat, on one line, arXiv first."""
    L = spec["links"]
    rows = []
    if spec.get("arxiv_id"):
        rows.append(badge("arXiv", spec["arxiv_id"], "b31b1b", f"https://arxiv.org/abs/{spec['arxiv_id']}"))
    if L.get("paper"):
        rows.append(badge("Paper", "Blog", "0d6b5d", L["paper"]))
    if L.get("pdf"):
        rows.append(badge("Paper", "PDF", "b31b1b", L["pdf"]))
    for key, label in (("model", "🤗 Model"), ("data", "🤗 Dataset")):
        if L.get(key):
            rows.append(badge(label, L[key].rstrip("/").rsplit("/", 1)[-1], "yellow", L[key]))
    line = " ".join(rows)
    return line if spec.get("arxiv_id") else line + "\n<!-- ARXIV: run after-arxiv when the ID is announced -->"


def readme(spec):
    """A short README in the accepted shape; detail tables belong in docs/REPRODUCE.md, never here."""
    r = spec["readme"]
    authors = ", ".join(f'<b><a href="{a["url"]}">{a["name"]}</a></b>' if a.get("url") else f"<b>{a['name']}</b>" for a in r["authors"])
    aff = "" if spec.get("show_affiliations", True) is False else " &nbsp;•&nbsp; ".join(r.get("affiliations", []))
    out = ['<div align="center">', "", f"# {spec['title']}", "", links_block(spec), "", authors] + \
        (["<br>", f"<i>{aff}</i>"] if aff else []) + ["", "</div>", ""]
    if r.get("teaser"):
        out += ['<p align="center">', f'  <img src="{r["teaser"]["src"]}" width="800" alt="{r["teaser"]["alt"]}">', "</p>", ""]
    out += ["## Introduction", "", r["intro"], ""] + [f"- {b}" for b in r.get("bullets", [])] + [""]
    out += ["## News", ""] + [f"- **{n['date']}** {n['text']}" for n in r.get("news", [])] + [""]
    out += ["## Installation", "", "```bash", r["install"].strip(), "```", ""]
    q = r["quickstart"]
    out += ["## Quickstart", "", q["lead"], "", "```bash", q["code"].strip(), "```", ""]
    if q.get("pointer"):
        out += [q["pointer"], ""]
    for key, title in (("predictors", "Trained Predictors"), ("measure", "Measure a New Model")):
        sec = r.get(key)
        if not sec:
            continue
        out += [f"## {title}", ""]
        if sec.get("lead"):
            out += [sec["lead"], ""]
        if sec.get("table"):
            out += [sec["table"].strip(), ""]
        if sec.get("code"):
            out += ["```" + sec.get("lang", "bash"), sec["code"].strip(), "```", ""]
        if sec.get("note"):
            out += [sec["note"], ""]
    out += ["## Citation", "", "```bibtex", r["bibtex"].strip(), "```", "", "## License", "", r["license"], ""]
    return "\n".join(out)


def readme_shape(text):
    """Problems of an existing README against the accepted shape."""
    heads = [l[3:].strip() for l in text.splitlines() if l.startswith("## ")]
    problems = [f"missing section: {s}" for s in SECTIONS if s not in heads]
    order = [h for h in heads if h in SECTIONS]
    if order != [s for s in SECTIONS if s in order]:
        problems.append("sections out of order: " + ", ".join(order))
    n = len(text.splitlines())
    if n > MAX_LINES:
        problems.append(f"{n} lines; move detail tables to docs/REPRODUCE.md")
    tables = sum(1 for l in text.splitlines() if re.match(r"^\|\s*:?-{3}", l))
    if tables > 1:
        problems.append(f"{tables} tables; keep at most the predictors table")
    return problems


def citation_cff(spec):
    c = spec.get("citation") or {}
    authors = "".join(f"  - given-names: {a['given']}\n    family-names: {a['family']}\n" for a in c.get("authors", []))
    lines = ["cff-version: 1.2.0", "message: If you use this work, please cite it.", f'title: "{spec["title"]}"', "authors:", authors.rstrip("\n")]
    if c.get("date"):
        lines.append(f"date-released: {c['date']}")
    if spec["links"].get("paper"):
        lines.append(f"url: {spec['links']['paper']}")
    if spec["links"].get("code"):
        lines.append(f"repository-code: {spec['links']['code']}")
    if spec.get("arxiv_id"):
        a = spec["arxiv_id"]
        lines += [f"doi: 10.48550/arXiv.{a}", "identifiers:", "  - type: url", f'    value: "https://arxiv.org/abs/{a}"',
                  "    description: arXiv abstract page", "  - type: doi", f"    value: 10.48550/arXiv.{a}", "    description: arXiv DOI"]
    return "\n".join(lines) + "\n"


def llms_txt(spec):
    L = spec["links"]
    out = [f"# {spec['title']}", "", f"> {spec.get('summary', '').strip()}", ""]
    if spec.get("arxiv_id"):
        out.append(f"- [arxiv](https://arxiv.org/abs/{spec['arxiv_id']})")
    out += [f"- [{k}]({v})" for k, v in L.items() if v]
    return "\n".join(out) + "\n"


def active_gh():
    out = run(["gh", "auth", "status"], check=False).stdout + run(["gh", "auth", "status"], check=False).stderr
    m = re.findall(r"account (\S+).*?\n\s*- Active account: true", out, re.S)
    return m[0] if m else None


def release_notes(spec):
    links = ([("arXiv", f"https://arxiv.org/abs/{spec['arxiv_id']}")] if spec.get("arxiv_id") else []) + \
        [(k, v) for k, v in spec["links"].items() if v]
    return "\n".join(f"- {k}: {v}" for k, v in links)


def github_step(gh, spec, work, apply):
    acts = []
    repo = gh["repo"]
    desc = spec.get("repo_description") or spec["title"]
    topics = gh.get("topics", [])
    acts.append(f"about: description '{desc[:60]}', homepage {spec['links'].get('paper', '')}, topics {', '.join(topics) or '(none)'}")
    clone = Path(gh["clone_path"]).expanduser() if gh.get("clone_path") else None
    touched = []
    if clone and (clone / ".git").exists():
        rd = clone / "README.md"
        current = rd.read_text(encoding="utf-8") if rd.exists() else ""
        shape = readme_shape(current) if current else ["no README"]
        acts += ["readme: " + p for p in shape] or ["readme: matches the accepted shape"]
        if spec.get("readme"):
            gen = readme(spec)
            (Path(work) / "README.generated.md").write_text(gen, encoding="utf-8", newline="\n")
            acts.append(f"readme: generated {len(gen.splitlines())} lines in work/README.generated.md")
            if spec["readme"].get("write") and gen != current:
                acts.append("readme: replace README.md with the generated one")
                if apply:
                    rd.write_text(gen, encoding="utf-8", newline="\n")
                    touched.append("README.md")
        else:
            acts.append("readme: add launch.json readme to generate the README")
        for name, body in (("CITATION.cff", citation_cff(spec) if spec.get("citation") else None), ("llms.txt", llms_txt(spec) if spec.get("summary") else None)):
            if body is None:
                continue
            f = clone / name
            if f.exists() and f.read_text(encoding="utf-8") == body:
                acts.append(f"{name}: current")
            else:
                acts.append(f"{name}: {'update' if f.exists() else 'add'}")
                if apply:
                    f.write_text(body, encoding="utf-8", newline="\n")
                    touched.append(name)
    else:
        acts.append("clone: no clone_path; README, CITATION.cff and llms.txt skipped")
    tag = spec.get("release_tag")
    if tag:
        acts.append(f"release: {tag} with paper links (skipped when the tag exists)")
    acts.append("social preview: upload work/banner_x.png in Settings > Social preview (GitHub has no API for it)")
    if not apply:
        return acts
    prev = active_gh()
    try:
        if gh.get("gh_account") and gh["gh_account"] != prev:
            run(["gh", "auth", "switch", "-u", gh["gh_account"]])
        cmd = ["gh", "repo", "edit", repo, "--description", desc]
        if spec["links"].get("paper"):
            cmd += ["--homepage", spec["links"]["paper"]]
        for t in topics:
            cmd += ["--add-topic", t]
        run(cmd)
        if touched:
            acts.append("repo push: " + git_push(clone, "Update paper links and citation", touched))
        if tag and run(["gh", "release", "view", tag, "-R", repo], check=False).returncode:
            notes = release_notes(spec)
            run(["gh", "release", "create", tag, "-R", repo, "--title", spec["title"], "--notes", notes])
            acts.append(f"release: created {tag}")
    finally:
        if gh.get("gh_account") and prev and prev != gh["gh_account"]:
            run(["gh", "auth", "switch", "-u", prev], check=False)
    return acts


def readme_drafts(spec, paper_text, rewriter, call_model):
    """Answer-first summary and a short FAQ for the README, as drafts for the author to place."""
    system = ("Write two Markdown sections for a research code repository README, using only facts in the paper. "
              "1) '## Summary': three sentences that answer what the paper measured and found, with the key numbers. "
              "2) '## FAQ': four questions a practitioner would search for, each answered in two sentences with numbers. "
              "Plain English, no hype. Output only the Markdown.")
    return call_model(rewriter, system, f"Title: {spec['title']}\n\n{paper_text[:50000]}")
