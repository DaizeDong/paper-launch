"""The author's own outlets: the personal site and the paper's GitHub repository.

Every function returns a list of actions as text. With apply=False nothing is written; with
apply=True the files are edited, committed and pushed. Hand-written parts of a README are never
touched: the links block lives between markers, and the answer-first summary and FAQ are drafts.
"""
import datetime
import json
import re
import shutil
import subprocess
from pathlib import Path

MARK_A, MARK_B = "<!-- paper-launch:links -->", "<!-- /paper-launch:links -->"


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
            shutil.copy2(src, dst)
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
def links_block(spec):
    L = spec["links"]
    rows = []
    if spec.get("arxiv_id"):
        rows.append(f"[![arXiv](https://img.shields.io/badge/arXiv-{spec['arxiv_id']}-b31b1b.svg)](https://arxiv.org/abs/{spec['arxiv_id']})")
    for key, label, color in (("paper", "Blog", "0a7bbb"), ("pdf", "PDF", "555555"), ("model", "HF-Model", "ffbf00"), ("data", "HF-Dataset", "ffbf00")):
        if L.get(key):
            rows.append(f"[![{label}](https://img.shields.io/badge/{label}-link-{color}.svg)]({L[key]})")
    return MARK_A + "\n" + " ".join(rows) + "\n" + MARK_B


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
    return "\n".join(lines) + "\n"


def llms_txt(spec):
    L = spec["links"]
    out = [f"# {spec['title']}", "", f"> {spec.get('summary', '').strip()}", ""]
    out += [f"- [{k}]({v})" for k, v in L.items() if v]
    return "\n".join(out) + "\n"


def active_gh():
    out = run(["gh", "auth", "status"], check=False).stdout + run(["gh", "auth", "status"], check=False).stderr
    m = re.findall(r"account (\S+).*?\n\s*- Active account: true", out, re.S)
    return m[0] if m else None


def github_step(gh, spec, work, apply):
    acts = []
    repo = gh["repo"]
    desc = spec.get("repo_description") or spec["title"]
    topics = gh.get("topics", [])
    acts.append(f"about: description '{desc[:60]}', homepage {spec['links'].get('paper', '')}, topics {', '.join(topics) or '(none)'}")
    clone = Path(gh["clone_path"]).expanduser() if gh.get("clone_path") else None
    touched = []
    if clone and (clone / ".git").exists():
        readme = clone / "README.md"
        text = readme.read_text(encoding="utf-8") if readme.exists() else ""
        block = links_block(spec)
        if MARK_A in text:
            new = re.sub(re.escape(MARK_A) + r".*?" + re.escape(MARK_B), lambda m: block, text, flags=re.S)
            acts.append("readme: refresh links block" if new != text else "readme: links block current")
            if apply and new != text:
                readme.write_text(new, encoding="utf-8", newline="\n")
                touched.append("README.md")
        else:
            acts.append(f"readme: no {MARK_A} marker; add it where the badges belong (block in work/readme_links.md)")
        (Path(work) / "readme_links.md").write_text(block + "\n", encoding="utf-8", newline="\n")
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
            notes = "\n".join(f"- {k}: {v}" for k, v in spec["links"].items() if v)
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
