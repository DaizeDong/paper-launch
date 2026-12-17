#!/usr/bin/env python3
"""paper-launch: plan, review, approve and post one paper launch.

    python paper_launch.py plan    <launch>            generate and check copy, build banners and the review page
    python paper_launch.py review  <launch>            rebuild banners and the review page from copy.json
    python paper_launch.py approve <launch> [--only x,linkedin]  record approval per platform (run after reading the page)
    python paper_launch.py post    <launch> [--only x,reddit] [--dry-run] [--update]
    python paper_launch.py geo     <launch>            citation tags check, IndexNow, Search Console
    python paper_launch.py site    <launch> [--apply]  home news item, post staging, publications entry, push
    python paper_launch.py github  <launch> [--apply]  repo About and topics, short README, CITATION.cff, llms.txt, release
    python paper_launch.py zh-blog <launch> [--source blog.md]  translate, check and condense the Chinese blog for Zhihu and Juejin
    python paper_launch.py arxiv-id <launch> [--account]   find the arXiv ID (public API, or the logged-in account page)
    python paper_launch.py after-arxiv <launch> [<arxiv-id>] [--apply]  arXiv into code repo, HF cards, site; outreach drafts
    python paper_launch.py audit   <launch> [--accept-flagged]  result checks, cross-refs, counts, numbers in outputs
    python paper_launch.py arxiv-replace <launch> [--apply [--agree] [--submit]]  build and upload a new arXiv version
    python paper_launch.py polish  <launch> [--export units.json | --reply reply.json] [--apply]  protected paragraph polish
    python paper_launch.py fontcheck <launch>          printed text size of figures and tables in the built PDF
    python paper_launch.py release-check <launch> [--skip links] [--start N]  the launch's full check, then the manual steps
    python paper_launch.py stale   <launch>            open every public page of the launch and list stale wording
    python paper_launch.py followup <launch> <file> [--apply]  replies, comments and edits on posts that already exist

<launch> names a folder under the companion's launches/ holding launch.json (see SKILL.md).
"""
import argparse
import datetime
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import copywriter  # noqa: E402
import adapters  # noqa: E402
import arxiv_steps  # noqa: E402
import checks  # noqa: E402
import followups  # noqa: E402
import polish  # noqa: E402
import outlets  # noqa: E402
from skill_config import load_config  # noqa: E402


def layout():
    from fleet_guards.runtime import layout as lay
    return lay(source_root=REPO)


def settings():
    cfg = load_config(__file__)
    keys = ["author", "platforms", "reddit_subreddit", "browser", "rewriter"]
    s = {k: cfg.get("settings", "/" + k) for k in keys}
    for opt in ("site", "github", "zh_blog"):
        try:
            s[opt] = cfg.get("settings", "/" + opt)
        except Exception:
            s[opt] = None
    return json.loads(json.dumps(s, default=lambda o: dict(o) if hasattr(o, "keys") else list(o)))


def load_spec(lay, launch):
    p = lay.read_path("launch-spec", launch=launch)
    if p is None:
        sys.exit(f"no launch.json for '{launch}'; write launches/{launch}/launch.json in the companion first")
    spec = json.loads(p.read_text(encoding="utf-8"))
    for key in ("title", "paper", "links"):
        if key not in spec:
            sys.exit(f"launch.json lacks '{key}'")
    return spec


def work_dir(lay, launch):
    d = Path(lay.path("work")) / launch
    d.mkdir(parents=True, exist_ok=True)
    return d


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def copy_sha(c):
    """Hash of one platform's copy, so approving or editing one platform leaves the others alone."""
    return hashlib.sha256(json.dumps(c, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


# ---------------- banner ----------------
BANNER = """<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0}body{overflow:hidden;background:#0e1222}</style></head>
<body><svg id="s"></svg><script>
const W=__W__,H=__H__,NS='http://www.w3.org/2000/svg',s=document.getElementById('s');
s.setAttribute('width',W);s.setAttribute('height',H);
function el(t,a,p=s){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);p.appendChild(e);return e;}
let seed=__SEED__;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const defs=el('defs',{});const bg=el('linearGradient',{id:'bg',x1:0,y1:0,x2:1,y2:1},defs);
el('stop',{offset:'0','stop-color':'__C0__'},bg);el('stop',{offset:'1','stop-color':'__C1__'},bg);
const pf=el('linearGradient',{id:'pf',gradientUnits:'userSpaceOnUse',x1:0,y1:0,x2:W,y2:0},defs);
el('stop',{offset:'0.1','stop-color':'__A__','stop-opacity':0},pf);el('stop',{offset:'0.45','stop-color':'__A__','stop-opacity':0.35},pf);el('stop',{offset:'1','stop-color':'__B__','stop-opacity':0.3},pf);
const gl=el('radialGradient',{id:'gl'},defs);el('stop',{offset:'0','stop-color':'__A__','stop-opacity':0.55},gl);el('stop',{offset:'1','stop-color':'__A__','stop-opacity':0},gl);
el('rect',{x:0,y:0,width:W,height:H,fill:'url(#bg)'});
const step=30,fade=x=>Math.min(1,Math.max(0,(x/W-0.18)/0.35));
const paths=[0.30,0.52,0.70].map((b,i)=>{const a=0.10+0.05*i,f=1.6+0.7*i,ph=1.3*i+rnd();return x=>H*(b+a*Math.sin(f*Math.PI*x/W+ph));});
for(const f of paths){let d='';for(let x=0;x<=W+10;x+=10)d+=(d?' L ':'M ')+x.toFixed(1)+' '+f(x).toFixed(1);el('path',{d,fill:'none',stroke:'url(#pf)','stroke-width':1.3});}
for(let c=0;c<=W/step+1;c++)for(let r=0;r<=H/step+1;r++){const x=c*step+(r%2?step/2:0),y=r*step,fd=fade(x);if(fd<=0)continue;
 const lit=paths.some(f=>Math.abs(f(x)-y)<step*0.5)&&rnd()<0.2;
 if(lit){el('circle',{cx:x,cy:y,r:11,fill:'url(#gl)',opacity:fd});el('circle',{cx:x,cy:y,r:2.6,fill:rnd()<0.5?'__A__':'__B__',opacity:fd});}
 else el('circle',{cx:x,cy:y,r:1.4,fill:'#3a4068',opacity:(0.55*fd).toFixed(2)});}
</script></body></html>"""

SIZES = {"x": (1500, 500), "linkedin": (1584, 396)}


def banners(work, seed=11, palette=("#0e1222", "#171a36", "#a78bfa", "#93c5fd")):
    """Abstract, text-free banners: a faint field of points, a few lit along smooth paths."""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        for name, (w, h) in SIZES.items():
            src = (BANNER.replace("__W__", str(w)).replace("__H__", str(h)).replace("__SEED__", str(seed))
                   .replace("__C0__", palette[0]).replace("__C1__", palette[1]).replace("__A__", palette[2]).replace("__B__", palette[3]))
            hp = work / f"banner_{name}.html"
            hp.write_text(src, encoding="utf-8", newline="\n")
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(hp.as_uri())
            pg.wait_for_timeout(300)
            out[name] = work / f"banner_{name}.png"
            pg.screenshot(path=str(out[name]))
            pg.close()
        b.close()
    return out


# ---------------- review page ----------------
def review_page(work, spec, copy, banner_paths):
    figs = {f["name"]: f.get("png") or f.get("file") for f in spec.get("figures", [])}

    def esc(t):
        return html.escape(t or "")

    def block(label, text):
        return f'<div class="field"><div class="lab">{esc(label)} <span class="n">{len(text or "")} chars</span></div><pre>{esc(text)}</pre></div>'

    cards = []
    for plat, c in copy["platforms"].items():
        parts = []
        for key, val in c["copy"].items():
            if isinstance(val, list) and val and isinstance(val[0], str) and key == "posts":
                parts += [block(f"post {i + 1} ({copywriter.x_len(v)}/280)", v) for i, v in enumerate(val)]
            elif isinstance(val, list):
                parts.append(block(key, ", ".join(map(str, val))))
            else:
                parts.append(block(key, str(val)))
        used = sorted({n for n in figs if "[[fig:" + n + "]]" in json.dumps(c["copy"], ensure_ascii=False)} |
                      set(c["copy"].get("images", []) if isinstance(c["copy"].get("images"), list) else []))
        imgs = "".join(f'<figure><img src="{Path(figs[n]).as_uri()}"><figcaption>{esc(n)}</figcaption></figure>' for n in used if n in figs and figs[n])
        flags = "".join(f"<li>{esc(p)}</li>" for p in c["problems"] + c["notes"])
        status = "bad" if c["problems"] else "ok"
        mark = ' <span class="n">approved, verbatim</span>' if c.get("approved") else ""
        cards.append(f'<section class="card {status}"><h2>{esc(plat)}{mark}</h2>'
                     f'<ul class="flags">{flags or "<li>All checks passed.</li>"}</ul>{"".join(parts)}<div class="imgs">{imgs}</div></section>')
    bimgs = "".join(f'<figure><img src="{p.as_uri()}"><figcaption>{esc(n)}</figcaption></figure>' for n, p in banner_paths.items())
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Launch Review</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{{--bg:#f7f7f9;--fg:#1b1d23;--card:#fff;--line:#e3e4ea;--bad:#b42318;--ok:#067647}}
@media (prefers-color-scheme:dark){{:root{{--bg:#111318;--fg:#e8e9ee;--card:#1a1d24;--line:#2c3039;--bad:#f97066;--ok:#47cd89}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;margin:0;padding:16px}}
main{{max-width:1100px;margin:0 auto}} .card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin:16px 0}}
.card.bad{{border-color:var(--bad)}} .flags li{{color:var(--bad)}} .card.ok .flags li{{color:var(--ok)}}
pre{{white-space:pre-wrap;word-break:break-word;background:var(--bg);padding:10px;border-radius:6px;margin:4px 0 12px}}
.lab{{font-weight:600}} .n{{font-weight:400;opacity:.6;font-size:13px}} img{{max-width:100%;border:1px solid var(--line);border-radius:6px}}
.imgs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}} figure{{margin:0}} figcaption{{font-size:13px;opacity:.7}}
</style></head><body><main><h1>Launch Review: {esc(spec['title'])}</h1>
<p>Read every card. Red cards have problems to fix in copy.json before approval. When everything is right, run <code>paper_launch.py approve &lt;launch&gt;</code>.</p>
<section class="card"><h2>Banners</h2><div class="imgs">{bimgs}</div></section>{''.join(cards)}</main></body></html>"""
    out = work / "review.html"
    out.write_text(page, encoding="utf-8", newline="\n")
    return out


# ---------------- commands ----------------
def cmd_plan(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    paper = Path(spec["paper"]).read_text(encoding="utf-8")
    plats = [p for p in (args.only.split(",") if args.only else s["platforms"]) if p in copywriter.PLATFORMS]
    out = {"title": spec["title"], "generated": datetime.datetime.now().isoformat(timespec="seconds"), "platforms": {}}
    approved = spec.get("copy_files") or {}
    for plat in plats:
        if plat in approved:  # owner-approved text is used verbatim and only checked
            copy = copywriter.load_approved(plat, approved[plat])
            out["platforms"][plat] = {"copy": copy, "approved": True, "notes": ["approved, verbatim"],
                                      "problems": copywriter.rules_check(plat, copy, spec, paper)}
            continue
        print("writing", plat, flush=True)
        try:
            copy = copywriter.generate(plat, spec, paper, s["rewriter"], s)
        except Exception as e:
            out["platforms"][plat] = {"copy": {}, "problems": [f"generation failed: {e}"], "notes": []}
            continue
        notes = copywriter.deai(plat, copy, paper, s["rewriter"]) if not args.no_deai else ["de-AI skipped"]
        out["platforms"][plat] = {"copy": copy, "problems": copywriter.rules_check(plat, copy, spec, paper), "notes": notes}
    dst = lay.write_path("launch-copy", launch=args.launch)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    cmd_review(args)


def cmd_review(args):
    lay = layout()
    spec = load_spec(lay, args.launch)
    cp = lay.read_path("launch-copy", launch=args.launch)
    if cp is None:
        sys.exit("no copy.json yet; run plan first")
    copy = json.loads(cp.read_text(encoding="utf-8"))
    paper = Path(spec["paper"]).read_text(encoding="utf-8")
    work = work_dir(lay, args.launch)
    s = settings()
    for plat, c in copy["platforms"].items():  # recheck after hand edits
        if plat in ("zhihu", "juejin") and (work / "blog.md").exists():
            # these platforms post blog.md, so the card shows and checks exactly that text
            c["copy"] = blog_copy(work, spec, s, c["copy"], plat)
            c["source"] = "blog.md"
            if spec.get("zh_blog_file"):
                c["approved"] = True
                c["notes"] = ["approved, verbatim"]
        if c["copy"]:
            c["problems"] = copywriter.rules_check(plat, c["copy"], spec, paper)
    cp.write_text(json.dumps(copy, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    page = review_page(work, spec, copy, banners(work, seed=spec.get("banner_seed", 11)))
    bad = [p for p, c in copy["platforms"].items() if c["problems"]]
    print("review page:", page)
    print("platforms with problems:", ", ".join(bad) or "none")


def cmd_approve(args):
    lay = layout()
    cp = lay.read_path("launch-copy", launch=args.launch)
    if cp is None:
        sys.exit("nothing to approve; run plan first")
    copy = json.loads(cp.read_text(encoding="utf-8"))
    want = args.only.split(",") if args.only else sorted(copy["platforms"])
    unknown = [p for p in want if p not in copy["platforms"]]
    if unknown:
        sys.exit("not in copy.json: " + ", ".join(unknown))
    bad = [p for p in want if copy["platforms"][p]["problems"]]
    if bad and not args.accept_flagged:
        sys.exit("these platforms still have problems: " + ", ".join(bad) + " (fix copy.json, or pass --accept-flagged)")
    ap = lay.read_path("launch-approval", launch=args.launch)
    old = json.loads(ap.read_text(encoding="utf-8")) if ap else {}
    plats = old.get("platforms") if isinstance(old.get("platforms"), dict) else {}  # an old whole-file approval is not carried over
    now = datetime.datetime.now().isoformat(timespec="seconds")
    for p in want:
        plats[p] = {"approved_at": now, "sha256": copy_sha(copy["platforms"][p]["copy"])}
    rec = {"platforms": plats}
    lay.write_path("launch-approval", launch=args.launch).write_text(json.dumps(rec, indent=1), encoding="utf-8", newline="\n")
    print("approved:", ", ".join(want))


def log(lay, launch, rec):
    p = lay.write_path("launch-log", launch=launch)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(rec, at=datetime.datetime.now().isoformat(timespec="seconds")), ensure_ascii=False) + "\n")


def posted(lay, launch):
    p = lay.read_path("launch-log", launch=launch)
    if p is None:
        return set()
    # an "updated" entry also means the article exists, so a plain post would publish a duplicate
    return {json.loads(l)["platform"] for l in p.read_text(encoding="utf-8").splitlines()
            if l and json.loads(l).get("status") in ("posted", "updated")}


def cmd_post(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    cp = lay.read_path("launch-copy", launch=args.launch)
    ap = lay.read_path("launch-approval", launch=args.launch)
    if cp is None or ap is None:
        sys.exit("approve the review page first")
    approval = json.loads(ap.read_text(encoding="utf-8"))
    copy = json.loads(cp.read_text(encoding="utf-8"))
    if not isinstance(approval.get("platforms"), dict):
        sys.exit("approval.json is in the old whole-file form; run approve again")
    ok = {p for p, a in approval["platforms"].items()
          if p in copy["platforms"] and a["sha256"] == copy_sha(copy["platforms"][p]["copy"])}
    want = args.only.split(",") if args.only else sorted(approval["platforms"])
    done = posted(lay, args.launch)
    work = work_dir(lay, args.launch)
    figure_png = {f["name"]: f.get("png") or f.get("file") for f in spec.get("figures", [])}
    ctx = {"spec": spec, "settings": s, "work": str(work), "figure_png": figure_png, "notes": [],
           "hero_image": figure_png.get(spec.get("hero_figure", "")), "x_images": {0: figure_png.get(spec.get("hero_figure", ""))}}
    plan = []
    updatable = {"zhihu": spec.get("zhihu_article"), "juejin": spec.get("juejin_draft")}
    for plat in want:
        if plat in done and not (args.update and updatable.get(plat)):
            print(plat, ": already posted, skipped")
        elif plat not in approval["platforms"]:
            print(plat, ": not approved, skipped")
        elif plat not in ok:
            print(plat, ": copy changed after approval; review and approve it again, skipped")
        elif plat not in adapters.ADAPTERS:
            print(plat, ": no adapter; post the reviewed copy by hand")
        else:
            plan.append(plat)
    if args.dry_run or not plan:
        print("would post:", ", ".join(plan) or "nothing")
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(s["browser"]["cdp_url"])
        for plat in plan:
            page = browser.contexts[0].new_page()
            try:
                url = adapters.ADAPTERS[plat](page, blog_copy(work, spec, s, copy["platforms"][plat]["copy"], plat), ctx)
                log(lay, args.launch, {"platform": plat, "status": "updated" if plat in done else "posted", "url": url})
                print(plat, ": posted", url or "")
            except Exception as e:
                log(lay, args.launch, {"platform": plat, "status": "unclear", "error": str(e)[:300]})
                print(plat, ": UNCLEAR, check the platform before rerunning:", str(e)[:200])
            finally:
                page.close()
    for n in ctx["notes"]:
        print("note:", n)


def cmd_geo(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    site, page_url = s.get("site"), spec.get("links", {}).get("paper")
    if not site or not page_url:
        sys.exit("geo needs settings /site and links.paper")
    missing = adapters.citation_check(page_url, spec.get("arxiv_id"))
    print("citation tags missing:", ", ".join(missing) or "none")
    log(lay, args.launch, {"platform": "citation-check", "status": "checked", "missing": missing})
    if site.get("indexnow_key"):
        urls = [page_url] + [u for u in (spec["links"].get("pdf"), site["base_url"].rstrip("/") + "/") if u]
        code = adapters.indexnow(site, urls)
        print("IndexNow:", code)
        log(lay, args.launch, {"platform": "indexnow", "status": "posted" if code in (200, 202) else "failed", "code": code})
    if site.get("search_console"):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(s["browser"]["cdp_url"])
            page = browser.contexts[0].new_page()
            try:
                res = adapters.search_console(page, site["base_url"].rstrip("/") + "/", page_url)
            finally:
                page.close()
        print("Search Console:", res)
        log(lay, args.launch, {"platform": "search-console", "status": res})


def cmd_site(args):
    lay, s = layout(), settings()
    if not s.get("site"):
        sys.exit("site step needs settings /site")
    spec = load_spec(lay, args.launch)
    for a in outlets.site_step(s["site"], spec, args.launch, args.apply):
        print(a)
    if args.apply:
        log(lay, args.launch, {"platform": "site", "status": "posted"})
    else:
        print("(dry run; pass --apply to write, commit and push)")


def cmd_github(args):
    lay, s = layout(), settings()
    if not s.get("github"):
        sys.exit("github step needs settings /github")
    spec = load_spec(lay, args.launch)
    work = work_dir(lay, args.launch)
    gh = dict(s["github"], **spec.get("github", {}))
    for a in outlets.github_step(gh, spec, work, args.apply):
        print(a)
    paper = Path(spec["paper"]).read_text(encoding="utf-8")
    try:
        draft = outlets.readme_drafts(spec, paper, s["rewriter"], copywriter.call_model)
        (work / "readme_summary_faq.md").write_text(draft, encoding="utf-8", newline="\n")
        print("README summary and FAQ draft:", work / "readme_summary_faq.md")
    except copywriter.RewriterError as e:
        print("README draft skipped:", e)
    if args.apply:
        log(lay, args.launch, {"platform": "github", "status": "posted"})
    else:
        print("(dry run; pass --apply to edit, commit, push and release)")


def zh_title(spec, s):
    prefix = (s.get("zh_blog") or {}).get("title_prefix", "【研究分享】")
    return prefix + (spec.get("zh_question") or spec["title"])


def cmd_zh_blog(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    zb = s.get("zh_blog") or {}
    src = copywriter.strip_status(Path(args.source or spec.get("blog_source") or spec["paper"]).read_text(encoding="utf-8"))
    for pat in spec.get("blog_strip", []):  # further source-only lines
        src = re.sub(pat, "", src, flags=re.M)
    work = work_dir(lay, args.launch)
    if spec.get("zh_blog_file"):  # owner-approved blog: used verbatim, only checked
        blog = Path(spec["zh_blog_file"]).read_text(encoding="utf-8")
        (work / "blog.md").write_text(blog, encoding="utf-8", newline="\n")
        bprob = copywriter.zh_problems(src, blog, condensed=True)
        report = {"title": zh_title(spec, s), "approved_verbatim": True, "blog_problems": bprob, "blog_chars": len(blog)}
        (work / "zh_blog_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print("blog (approved, verbatim):", work / "blog.md")
        print("problems:", json.dumps(bprob, ensure_ascii=False) if bprob else "none")
        return
    print("translating", flush=True)
    tr, tprob = copywriter.translate(src, s["rewriter"], zb.get("glossary", {}), zb.get("chunk_chars", 9000))
    (work / "translation.md").write_text(tr, encoding="utf-8", newline="\n")
    figs = spec.get("zh_blog_figures") or [f["name"] for f in spec.get("figures", [])]
    print("condensing", flush=True)
    blog, bprob = copywriter.condense(tr, s["rewriter"], figs, zb.get("condense_ratio", 0.4), zb.get("key_formulas", 3))
    blog = copywriter.strip_status(blog)
    (work / "blog.md").write_text(blog, encoding="utf-8", newline="\n")
    report = {"title": zh_title(spec, s), "translation_chunks_with_problems": tprob, "blog_problems": bprob,
              "translation_chars": len(tr), "blog_chars": len(blog)}
    (work / "zh_blog_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("translation:", work / "translation.md")
    print("blog:", work / "blog.md", f"({len(blog)} of {len(tr)} chars)")
    print("title:", report["title"])
    print("problems:", json.dumps({"translation": tprob, "blog": bprob}, ensure_ascii=False) if (tprob or bprob) else "none")


def blog_copy(work, spec, s, copy, plat):
    """Zhihu and Juejin post the checked Chinese blog when zh-blog has produced one."""
    p = work / "blog.md"
    if plat not in ("zhihu", "juejin") or not p.exists():
        return copy
    names = {f["name"] for f in spec.get("figures", [])}
    body = re.sub(r"!\[[^\]]*\]\([^)]*?([\w-]+)\.(?:svg|png|pdf|jpg)\)",
                  lambda m: "[[fig:" + m.group(1) + "]]" if m.group(1) in names else m.group(0), p.read_text(encoding="utf-8"))
    body = re.sub(r"\A\s*# [^\n]*\n+", "", body)  # the title field holds the title; a leading H1 would repeat it
    prefix = (s.get("zh_blog") or {}).get("title_prefix", "【研究分享】")
    own = copy.get("title") or ""
    while prefix and own.startswith(prefix):  # a title that already carries the prefix would get it twice
        own = own[len(prefix):]
    title = zh_title(spec, s) if spec.get("zh_question") or not own else prefix + own
    out = dict(copy, title=title, body=body)
    if plat == "juejin" and (spec.get("zh_blog_file") or not out.get("summary")):  # an approved blog supplies its own summary
        out["summary"] = re.sub(r"\s+", " ", re.sub(r"[#*>\[\]()!]", "", body))[:100]
    return out


def browser_page(s):
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(s["browser"]["cdp_url"])
    return pw, browser.contexts[0].new_page()


def cmd_arxiv_id(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    found = arxiv_steps.api_lookup(spec["title"], (s.get("author") or {}).get("name", ""))
    print("arXiv API:", f"{found[0]} (v{found[1]})" if found else "no entry with this title and author yet")
    if found or spec.get("arxiv_id"):
        print(arxiv_steps.live_author_report(found[0] if found else spec["arxiv_id"]))
    if args.account:
        pw, page = browser_page(s)
        try:
            rows, quota = arxiv_steps.account_rows(page)
        finally:
            page.close()
            pw.stop()
        mine = [r for r in rows if arxiv_steps.norm(spec["title"]) in arxiv_steps.norm(r["text"])]
        print("account:", ", ".join(r["id"] for r in mine) or "no owned article with this title")
        if quota:
            print("account:", quota)
    if found or args.account:
        print('set "arxiv_id" in launch.json, then run after-arxiv')


def cmd_after_arxiv(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    aid = arxiv_steps.resolve_id(spec, s, args.arxiv_id)
    if spec.get("arxiv_id") != aid:
        print(f'note: launch.json has no arxiv_id {aid}; set it so github and geo use it too')
    work = work_dir(lay, args.launch)
    for a in arxiv_steps.outlets_step(dict(spec, arxiv_id=aid), s, aid, work, args.apply):
        print(a)
    print(arxiv_steps.live_author_report(aid))
    urls = {}
    p = lay.read_path("launch-log", launch=args.launch)
    for l in (p.read_text(encoding="utf-8").splitlines() if p else []):
        r = json.loads(l)
        if r.get("status") == "posted" and r.get("url"):
            urls[r["platform"]] = r["url"]
    d = arxiv_steps.drafts(spec, aid, urls)
    out = work / "after_arxiv.md"
    out.write_text("# After arXiv " + aid + "\n\nNothing here has been sent. Each item goes out only after the author approves it.\n\n"
                   + "\n\n".join(f"## {k}\n\n{v}" for k, v in d.items()) + "\n", encoding="utf-8", newline="\n")
    print("drafts:", out)
    if args.apply:
        log(lay, args.launch, {"platform": "after-arxiv", "status": "posted", "arxiv_id": aid})
    else:
        print("(dry run; pass --apply to edit, commit, push and upload the cards)")


def run_audit(lay, launch, spec, accept=False):
    """Runs the audit, writes audit.json (the arxiv-replace gate reads it) and logs the result."""
    work = work_dir(lay, launch)
    rep = arxiv_steps.audit(spec)
    rep["accepted"] = bool(accept and rep["problems"])
    (work / "audit.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    log(lay, launch, {"platform": "audit", "status": "clean" if rep["ok"] else "accepted" if rep["accepted"] else "problems",
                      "problems": len(rep["problems"])})
    return rep


def cmd_audit(args):
    lay = layout()
    spec = load_spec(lay, args.launch)
    rep = run_audit(lay, args.launch, spec, args.accept_flagged)
    for c in rep["commands"]:
        print(f"check {c['code']}: {c['cmd']}")
    print("arXiv authors (new submission and replacement):", rep["arxiv_authors"] or "(none in launch.json)")
    for p in rep["problems"]:
        print("problem:", p)
    print("audit:", "clean" if rep["ok"] else ("accepted with problems" if rep["accepted"] else "problems; arxiv-replace stays blocked"))


def cmd_polish(args):
    lay = layout()
    spec = load_spec(lay, args.launch)
    work = work_dir(lay, args.launch)
    opt = polish.options(spec)
    src_path = Path(opt["source"])
    src = src_path.read_bytes().decode("utf-8")
    if args.export:
        units = polish.export_units(src, opt)
        Path(args.export).write_text(json.dumps(units, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"exported {len(units)} units -> {args.export}; answer as [{{\"id\", \"text\"}}] and pass it with --reply")
        return
    if args.reply:
        reply = json.loads(Path(args.reply).read_text(encoding="utf-8"))
    else:
        units = polish.export_units(src, opt)
        print(f"polishing {len(units)} units through llmcall")
        reply = polish.ask_model(units, opt)
        (work / "polish_reply.json").write_text(json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    out, rep = polish.merge(src, reply, opt)
    (work / "polish_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    (work / "polish_diff.md").write_text(polish.diff_markdown(rep), encoding="utf-8", newline="\n")
    for r in rep["units"]:
        if r["status"] == "rejected":
            print(f"{r['id']} [{r['section'][:28]}] kept: {'; '.join(r['reasons'])}")
    print(json.dumps(rep["summary"], ensure_ascii=False))
    if out is None:
        sys.exit("structure check failed; nothing written")
    (work / "polished.md").write_text(out, encoding="utf-8", newline="")
    print("diff for the author:", work / "polish_diff.md")
    if args.apply:
        src_path.write_text(out, encoding="utf-8", newline="")
        print("replaced", src_path)
    else:
        print("candidate:", work / "polished.md", "(pass --apply after the author has read the diff)")


def cmd_fontcheck(args):
    lay = layout()
    spec = load_spec(lay, args.launch)
    out, bad = checks.font_check(spec.get("fontcheck") or {})
    print("\n".join(out))
    if bad:
        print("\n".join([f"font check: {len(bad)} violation(s)"] + bad))
        sys.exit(1)
    print("font check: clean")


def cmd_release_check(args):
    lay = layout()
    spec = load_spec(lay, args.launch)
    skip = tuple(x for x in args.skip.split(",") if x)
    code = checks.release_check(spec, lambda: run_audit(lay, args.launch, spec), skip, args.start)
    log(lay, args.launch, {"platform": "release-check", "status": "clean" if code == 0 else "failed"})
    sys.exit(code)


def cmd_arxiv_replace(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    work = work_dir(lay, args.launch)
    aid = spec.get("arxiv_id") or sys.exit('set "arxiv_id" in launch.json first')
    block = arxiv_steps.audit_gate(spec, work)
    if block:
        sys.exit(block)
    pkg, acts = arxiv_steps.build_package(spec, work)
    for a in acts:
        print(a)
    found = arxiv_steps.api_lookup(spec["title"], (s.get("author") or {}).get("name", ""))
    print(f"replace {aid}" + (f" v{found[1]} with v{found[1] + 1}" if found else ""))
    comments = (spec.get("arxiv") or {}).get("comments")
    print("comments:", comments if comments is not None else "(left as they are)")
    ax = spec.get("arxiv") or {}
    abstract = ax.get("abstract")
    if ax.get("abstract_from_paper"):
        abstract = arxiv_steps.paper_abstract(Path(spec["paper"]).read_text(encoding="utf-8"))
        if not abstract:
            sys.exit("abstract_from_paper is set but the paper has no Abstract heading or bold Abstract line")
    print("abstract:", abstract if abstract is not None else "(left as it is)")
    authors = arxiv_steps.arxiv_authors(spec) or None
    bad = arxiv_steps.author_problems(authors or "")
    if bad:
        sys.exit("the arXiv authors field would not be names only: " + "; ".join(bad))
    print("authors:", authors or "(left as they are)")
    if not args.apply:
        print("(local dry run; --apply walks the replacement up to Submit Article, --apply --submit also submits)")
        return
    pw, page = browser_page(s)
    try:
        rows, quota = arxiv_steps.account_rows(page)
        row = next((r for r in rows if r["id"] == aid and r["replace"]), None)
        if not row:
            sys.exit(f"{aid} is not among the account's articles with a Replace link")
        if quota:
            print(quota)
        if row.get("resume"):
            print("resuming the unfinished replacement", row["resume"])
        steps = arxiv_steps.replace(page, row.get("resume") or row["replace"], pkg, comments, args.submit, args.agree, work,
                                    abstract, authors)
    except adapters.AdapterError as e:
        log(lay, args.launch, {"platform": "arxiv-replace", "status": "unclear", "error": str(e)[:300]})
        sys.exit(f"UNCLEAR, check https://arxiv.org/user/ before rerunning: {e}")
    finally:
        pw.stop()
    for st in steps:
        print(st)
    log(lay, args.launch, {"platform": "arxiv-replace", "status": "posted" if args.submit else "previewed", "arxiv_id": aid,
                           "package_sha256": sha(pkg)})


def public_urls(lay, launch, spec):
    """Every public page of the launch: launch.json links, everything the log recorded, and stale.urls."""
    urls = list((spec.get("links") or {}).values()) + list((spec.get("stale") or {}).get("urls", []))
    for k in ("zhihu_article",):
        if spec.get(k):
            urls.append(spec[k])
    if spec.get("arxiv_id"):
        urls += [f"https://arxiv.org/abs/{spec['arxiv_id']}", f"https://huggingface.co/papers/{spec['arxiv_id']}"]
    p = lay.read_path("launch-log", launch=launch)
    if p:
        for l in p.read_text(encoding="utf-8").splitlines():
            u = json.loads(l).get("url") if l else None
            if u and u.startswith("http") and not u.endswith("/published"):
                urls.append(u)
    return [u for u in dict.fromkeys(urls) if not re.search(r"\.(pdf|zip|safetensors)$", u)]


def cmd_stale(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    st = spec.get("stale") or {}
    if not st.get("patterns"):
        sys.exit('stale needs launch.json "stale": {"patterns": [...], "allow": [...], "urls": [...]}')
    urls = public_urls(lay, args.launch, spec)
    pw, page = browser_page(s)
    try:
        res = followups.stale_sweep(page, urls, st["patterns"], st.get("allow", []))
    finally:
        page.close()
        pw.stop()
    bad = 0
    frozen = st.get("frozen", {})  # URL -> why it cannot be changed (tweets, banned sub, mirrored abstracts)
    for r in res:
        if r["url"] in frozen and (r.get("hits") or r.get("error")):
            print("FROZEN", r["url"], "-", frozen[r["url"]], f"({len(r.get('hits', []))} stale)")
        elif r.get("error"):
            bad += 1
            print("UNREAD", r["url"], "-", r["error"])
        elif r["hits"]:
            bad += 1
            print("STALE ", r["url"])
            for h in r["hits"][:5]:
                print("        ...", h)
        else:
            print("ok    ", r["url"])
    log(lay, args.launch, {"platform": "stale-sweep", "status": "clean" if not bad else "found", "pages": len(res), "flagged": bad})
    sys.exit(1 if bad else 0)


def cmd_followup(args):
    lay, s = layout(), settings()
    spec = load_spec(lay, args.launch)
    f = Path(args.file)
    if not f.is_absolute():
        f = lay.read_path("launch-spec", launch=args.launch).parent / f
    acts = json.loads(f.read_text(encoding="utf-8"))
    name = f.stem
    done = set()
    p = lay.read_path("launch-log", launch=args.launch)
    if p:
        done = {json.loads(l)["platform"] for l in p.read_text(encoding="utf-8").splitlines() if l and json.loads(l).get("status") == "posted"}
    todo = [(i, a) for i, a in enumerate(acts) if followups.action_key(name, i, a) not in done]
    for i, a in enumerate(acts):
        print(("todo " if (i, a) in todo else "done ") + followups.action_key(name, i, a))
    if not args.apply or not todo:
        print("(dry run; pass --apply to post)" if todo else "nothing to do")
        return
    ctx = {"spec": spec, "settings": s, "notes": []}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pwm:
        browser = pwm.chromium.connect_over_cdp(s["browser"]["cdp_url"])
        for i, a in todo:
            key = followups.action_key(name, i, a)
            page = browser.contexts[0].new_page()
            page.set_viewport_size({"width": 1300, "height": 1400})
            try:
                url = followups.ACTIONS[a["kind"]](page, a, ctx)
                log(lay, args.launch, {"platform": key, "status": "posted", "url": url})
                print(key, ": done", url or "")
            except Exception as e:
                log(lay, args.launch, {"platform": key, "status": "failed", "error": str(e)[:300]})
                print(key, ": FAILED,", str(e)[:200])
            finally:
                page.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "review", "approve", "post", "geo", "site", "github", "zh-blog", "arxiv-id", "after-arxiv", "audit", "arxiv-replace",
                 "polish", "fontcheck", "release-check", "stale", "followup"):
        sp = sub.add_parser(name)
        sp.add_argument("launch")
        if name == "followup":
            sp.add_argument("file", help="follow-up JSON; a relative path is read from the launch folder")
            sp.add_argument("--apply", action="store_true")
        if name == "plan":
            sp.add_argument("--only", default="")
            sp.add_argument("--no-deai", action="store_true")
        if name == "approve":
            sp.add_argument("--accept-flagged", action="store_true")
            sp.add_argument("--only", default="", help="comma-separated platforms to approve; the others keep their approval")
        if name == "post":
            sp.add_argument("--only", default="")
            sp.add_argument("--dry-run", action="store_true")
            sp.add_argument("--update", action="store_true", help="update the existing articles named by launch.json zhihu_article and juejin_draft")
        if name in ("site", "github"):
            sp.add_argument("--apply", action="store_true")
        if name == "zh-blog":
            sp.add_argument("--source", default="")
        if name == "arxiv-id":
            sp.add_argument("--account", action="store_true", help="also read the owned articles on arxiv.org/user in the logged-in browser")
        if name == "after-arxiv":
            sp.add_argument("arxiv_id", nargs="?")
            sp.add_argument("--apply", action="store_true")
        if name == "audit":
            sp.add_argument("--accept-flagged", action="store_true")
        if name == "polish":
            sp.add_argument("--export", default="", help="write the units to this JSON file for an outside model and stop")
            sp.add_argument("--reply", default="", help="merge this reply file instead of calling llmcall")
            sp.add_argument("--apply", action="store_true", help="replace the source with the checked result")
        if name == "release-check":
            sp.add_argument("--skip", default="", help="comma-separated step kinds, or words from step names, to skip, such as links")
            sp.add_argument("--start", type=int, default=1, help="first step number to run")
        if name == "arxiv-replace":
            sp.add_argument("--apply", action="store_true", help="walk the replacement in the browser, stopping before Submit Article")
            sp.add_argument("--submit", action="store_true", help="with --apply, also click Submit Article")
            sp.add_argument("--agree", action="store_true", help="the author certifies the contact information and accepts arXiv's Submission Agreement; the walker ticks those two boxes")
    args = ap.parse_args()
    {"plan": cmd_plan, "review": cmd_review, "approve": cmd_approve, "post": cmd_post, "geo": cmd_geo,
     "site": cmd_site, "github": cmd_github, "zh-blog": cmd_zh_blog, "arxiv-id": cmd_arxiv_id,
     "after-arxiv": cmd_after_arxiv, "audit": cmd_audit, "arxiv-replace": cmd_arxiv_replace,
     "polish": cmd_polish, "fontcheck": cmd_fontcheck, "release-check": cmd_release_check,
     "stale": cmd_stale, "followup": cmd_followup}[args.cmd](args)


if __name__ == "__main__":
    main()
