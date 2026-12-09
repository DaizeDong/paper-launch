"""Post approved copy through the author's logged-in Chrome (DevTools endpoint), plus search indexing.

Each adapter takes (page, copy, ctx) and returns the public URL it produced or raises. ctx carries
the launch spec, image paths and settings. Adapters never log in, solve captchas or retry a post
that may have gone through: an unclear outcome is reported, not repeated.
"""
import json
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path


class AdapterError(RuntimeError):
    pass


def wait(sec):
    time.sleep(sec)


# ---------- X ----------
def post_x(page, copy, ctx):
    posts = copy["posts"]
    page.goto("https://x.com/compose/post")
    wait(5)
    for i, text in enumerate(posts):
        box = page.locator(f'[data-testid="tweetTextarea_{i}"]').first
        box.click()
        for j, line in enumerate(text.split("\n")):
            if line:
                page.keyboard.insert_text(line)
            if j < len(text.split("\n")) - 1:
                page.keyboard.press("Shift+Enter")
        img = (ctx.get("x_images") or {}).get(i)
        if img:
            page.locator('input[data-testid="fileInput"]').nth(i).set_input_files(img)
            wait(4)
        if i < len(posts) - 1:
            page.locator('[data-testid="addButton"]').click()
            wait(1)
    page.locator('[data-testid="tweetButton"]').click()
    wait(8)
    handle = ctx["settings"]["author"].get("handles", {}).get("x")
    if not handle:
        return None
    page.goto(f"https://x.com/{handle}")
    wait(6)
    first = posts[0][:40]
    for a in page.locator("article").all()[:6]:
        if first[:25] in a.inner_text():
            href = a.locator("time").first.locator("xpath=..").get_attribute("href")
            a.locator('[data-testid="caret"]').click()
            wait(1)
            page.get_by_role("menuitem", name=re.compile("Pin to your profile")).click()
            wait(1)
            c = page.locator('[data-testid="confirmationSheetConfirm"]')
            if c.count():
                c.click()
            return "https://x.com" + href
    raise AdapterError("posted, but the new post was not found on the profile; pin it by hand")


# ---------- Reddit ----------
def post_reddit(page, copy, ctx):
    sub = ctx["settings"].get("reddit_subreddit", "MachineLearning")
    page.goto(f"https://www.reddit.com/r/{sub}/submit/?type=TEXT")
    wait(7)
    page.locator('textarea[name="title"]').click()
    page.keyboard.type(copy["title"], delay=3)
    sw = page.get_by_text("Switch to Markdown")
    if sw.count() and sw.first.is_visible():
        sw.first.click()
        wait(1.5)
    body = page.locator('textarea[placeholder="Body text (optional)"]')
    body.click()
    body.fill(copy["body"])
    page.keyboard.type(" ")
    page.keyboard.press("Backspace")
    page.evaluate("() => window.scrollTo(0, 0)")
    flair = copy.get("flair", "Research")
    page.get_by_role("button", name=re.compile("flair", re.I)).first.click()
    wait(2)
    page.get_by_text(flair, exact=True).first.click(force=True)
    wait(0.5)
    page.get_by_role("button", name="Add", exact=True).click()
    wait(2)
    btn = page.get_by_role("button", name=re.compile("^Post$"))
    if btn.get_attribute("disabled") is not None:
        raise AdapterError("Post button disabled: the subreddit's title or flair check failed")
    btn.click()
    for _ in range(20):
        wait(1)
        if "/comments/" in page.url:
            return page.url
    raise AdapterError("submitted, but no post URL appeared; check the profile before retrying")


# ---------- Hacker News ----------
def post_hn(page, copy, ctx):
    page.goto("https://news.ycombinator.com/submit")
    wait(3)
    if not page.locator('input[name="title"]').count():
        raise AdapterError("not logged in to Hacker News")
    page.fill('input[name="title"]', copy["title"])
    page.fill('input[name="url"]', copy["url"])
    page.locator('input[type="submit"]').click()
    wait(5)
    page.goto("https://news.ycombinator.com/submitted?id=" + ctx["settings"]["author"].get("handles", {}).get("hn", ""))
    wait(3)
    link = page.locator("tr.athing").first.locator("xpath=following-sibling::tr[1]//a[contains(@href,'item?id=')]").last
    url = "https://news.ycombinator.com/" + link.get_attribute("href")
    if copy.get("comment"):
        page.goto(url)
        wait(3)
        box = page.locator('textarea[name="text"]')
        if box.count():
            box.fill(copy["comment"])
            page.locator('input[type="submit"]').click()
            wait(3)
        else:
            ctx["notes"].append("hn: no comment box for this account; the comment was not posted")
    return url


# ---------- Hugging Face Post ----------
def post_hf(page, copy, ctx):
    page.goto("https://huggingface.co/posts")
    wait(4)
    page.get_by_role("button", name=re.compile(r"New\s*Post")).first.click()
    wait(2)
    d = page.locator("dialog[open], [role=dialog]").first
    d.locator("textarea, [contenteditable=true]").first.fill(copy["text"])
    img = ctx.get("hero_image")
    if img and d.locator("input[type=file]").count():
        d.locator("input[type=file]").first.set_input_files(img)
        wait(4)
    d.get_by_role("button", name="Post", exact=True).click()
    wait(5)
    if "/posts/" not in page.url:
        raise AdapterError("no post URL after submitting")
    return page.url


# ---------- Juejin ----------
def post_juejin(page, copy, ctx):
    page.goto("https://juejin.cn/editor/drafts/new")
    wait(6)
    names = [f["name"] for f in ctx["spec"].get("figures", []) if "[[fig:" + f["name"] + "]]" in copy["body"]]
    urls = {}
    if names:
        with page.expect_file_chooser() as fc:
            page.locator('.bytemd-toolbar-left [bytemd-tippy-path="5"]').first.click()
        fc.value.set_files([ctx["figure_png"][n] for n in names])
        for _ in range(60):
            wait(1)
            md = page.evaluate("() => document.querySelector('.CodeMirror').CodeMirror.getValue()")
            urls = {m[0]: m[1] for m in re.findall(r"!\[([\w-]+)\.png\]\((https?:[^)\s]+)\)", md)}
            if len(urls) >= len(names):
                break
        if len(urls) < len(names):
            raise AdapterError("image upload did not finish")
    body = re.sub(r"\[\[fig:([\w-]+)\]\]", lambda m: f"![{m.group(1)}]({urls.get(m.group(1), '')})", copy["body"])
    page.evaluate("(m) => document.querySelector('.CodeMirror').CodeMirror.setValue(m)", body)
    page.locator("input.title-input, input[placeholder*='标题']").first.fill(copy["title"])
    wait(3)
    page.get_by_role("button", name="发布").first.click()
    wait(2)
    pop = page.locator("[class*=publish-popup]").first
    pop.get_by_text(copy.get("category", "人工智能"), exact=True).first.click()
    for tag in copy.get("tags", [])[:3]:
        pop.locator(".byte-select__content-wrap").first.click()
        page.keyboard.type(tag, delay=30)
        wait(1.5)
        opts = page.locator(".byte-select-option:visible")
        texts = [t.strip() for t in opts.all_inner_texts()]
        if texts:
            opts.nth(texts.index(tag) if tag in texts else 0).click()
        wait(0.6)
    pop.locator("textarea").first.fill(copy.get("summary", "")[:100])
    pop.get_by_role("button", name="确定并发布").click()
    wait(6)
    if "/published" not in page.url:
        raise AdapterError("publish did not finish (an unbound phone number blocks publishing)")
    return "https://juejin.cn/published"


# ---------- Zhihu ----------
def _zhihu_import(page, path):
    page.get_by_role("button", name="导入").first.click()
    wait(1)
    page.get_by_text("导入文档").locator("visible=true").first.click()
    wait(2)
    page.locator("[role=dialog] input[type=file], .Modal input[type=file]").first.set_input_files(str(path))


def _zhihu_clear(page):
    """Empty the editor and prove it: a failed clear once appended a new body to the old one."""
    for _ in range(3):
        page.locator("[contenteditable=true]").first.click()
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        wait(1.5)
        if len(page.evaluate("() => (document.querySelector('[contenteditable=true]') || {}).innerText || ''").strip()) < 5:
            return
    raise AdapterError("could not empty the Zhihu editor; nothing was imported")


def post_zhihu(page, copy, ctx):
    """Formulas survive only a Markdown import, and the importer needs hosted images: a docx import
    of the figures uploads them first, then the editor is emptied and the Markdown is imported.
    With launch.json zhihu_article set, the existing article is edited and updated in place."""
    work = Path(ctx["work"])
    existing = ctx["spec"].get("zhihu_article")
    names = [f["name"] for f in ctx["spec"].get("figures", []) if "[[fig:" + f["name"] + "]]" in copy["body"]]
    page.goto(existing.rstrip("/") + "/edit" if existing else "https://zhuanlan.zhihu.com/write")
    wait(6)
    urls = {}
    if names:
        if existing:
            _zhihu_clear(page)
        md = work / "zhihu_figs.md"
        md.write_text("\n\n".join(f"![]({ctx['figure_png'][n]})" for n in names), encoding="utf-8", newline="\n")
        docx = work / "zhihu_figs.docx"
        subprocess.run(["pandoc", str(md), "-o", str(docx)], check=True)
        _zhihu_import(page, docx)
        found = []
        for _ in range(60):
            wait(2)
            found = page.evaluate("() => Array.from(document.querySelectorAll('[contenteditable=true] img')).map(i => i.getAttribute('data-original') || i.src)")
            if len(found) >= len(names):
                break
        if len(found) < len(names):
            raise AdapterError("figure upload did not finish")
        urls = dict(zip(names, found))
    _zhihu_clear(page)
    body = re.sub(r"\[\[fig:([\w-]+)\]\]", lambda m: f"![]({urls.get(m.group(1), '')})", copy["body"])
    md = work / "zhihu_article.md"
    md.write_text(body, encoding="utf-8", newline="\n")
    _zhihu_import(page, md)
    wait(10)
    imgs = page.evaluate("() => document.querySelectorAll('[contenteditable=true] img').length")
    if imgs != len(names):
        raise AdapterError(f"editor holds {imgs} images, expected {len(names)}; not published")
    heading = next((l[3:].strip() for l in body.splitlines() if l.startswith("## ")), None)
    if heading:
        seen = page.evaluate("(h) => (document.querySelector('[contenteditable=true]').innerText.split(h).length - 1)", heading)
        if seen != 1:
            raise AdapterError(f"heading '{heading[:20]}' appears {seen} times; not published")
    t = page.locator("textarea[placeholder*='标题'], input[placeholder*='标题']").first
    t.click()
    page.keyboard.press("Control+A")
    page.keyboard.type(copy["title"], delay=20)
    wait(4)
    page.get_by_role("button", name="更新" if existing else "发布").last.click()
    wait(5)
    if "/edit" in page.url or "/write" in page.url:
        raise AdapterError("publish did not leave the editor; check the publish settings dialog")
    return page.url


# ---------- LinkedIn ----------
def post_linkedin(page, copy, ctx):
    page.goto("https://www.linkedin.com/feed/")
    wait(6)
    page.locator("div[role=button], button").filter(has_text=re.compile("发动态|Start a post")).first.click()
    wait(4)
    ed = page.locator("[contenteditable=true]").first
    ed.click()
    lines = copy["text"].strip().split("\n")
    for i, line in enumerate(lines):
        if line:
            page.keyboard.insert_text(line)
        if i < len(lines) - 1:
            page.keyboard.press("Enter")
    wait(3)
    btns = page.locator("dialog[open] button, [role=dialog] button")
    for i in range(btns.count()):
        if re.fullmatch(r"(发布|发帖|Post|动态|发动态)", (btns.nth(i).inner_text() or "").strip()):
            btns.nth(i).click()
            break
    else:
        raise AdapterError("post button not found in the composer")
    wait(10)
    return "https://www.linkedin.com/in/me/recent-activity/all/"


ADAPTERS = {"x": post_x, "reddit": post_reddit, "hn": post_hn, "hf": post_hf, "juejin": post_juejin,
            "zhihu": post_zhihu, "linkedin": post_linkedin}


# ---------- search indexing ----------
def indexnow(site, urls):
    host = re.sub(r"^https?://", "", site["base_url"]).strip("/")
    body = {"host": host, "key": site["indexnow_key"], "keyLocation": f"https://{host}/{site['indexnow_key']}.txt", "urlList": urls}
    req = urllib.request.Request("https://api.indexnow.org/IndexNow", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status


def citation_check(url):
    """Missing Google Scholar tags on the paper page."""
    html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
    need = ["citation_title", "citation_author", "citation_publication_date", "citation_pdf_url"]
    return [n for n in need if f'name="{n}"' not in html]


def search_console(page, site_url, page_url):
    """Request indexing for one URL and resubmit sitemap.xml in Google Search Console."""
    rid = urllib.request.quote(site_url, safe="")
    page.goto(f"https://search.google.com/search-console?resource_id={rid}")
    wait(5)
    box = page.locator("input[type=text]").first
    box.click()
    box.fill(page_url)
    page.keyboard.press("Enter")
    for _ in range(40):
        wait(2)
        if "请求编入索引" in page.inner_text("body") or "REQUEST INDEXING" in page.inner_text("body").upper():
            break
    page.locator("text=/请求编入索引|Request indexing/").locator("visible=true").first.click()
    result = "unknown"
    for _ in range(90):
        wait(2)
        t = page.inner_text("body")[-3000:]
        for key, val in (("已请求编入索引", "requested"), ("Indexing requested", "requested"), ("配额", "quota"), ("quota", "quota")):
            if key in t:
                result = val
        if result != "unknown":
            break
    page.goto(f"https://search.google.com/search-console/sitemaps?resource_id={rid}")
    wait(6)
    inp = page.locator('input[aria-label="输入站点地图网址"], input[aria-label="Enter sitemap URL"]')
    if inp.count():
        inp.click()
        page.keyboard.type("sitemap.xml", delay=40)
        page.keyboard.press("Enter")
        wait(6)
    return result


def after_arxiv(spec, arxiv_id):
    """Text drafts for the steps that need an arXiv ID; nothing is submitted."""
    title = spec["title"]
    code = spec.get("links", {}).get("code", "")
    return {
        "hf_daily_papers": f"Submit https://arxiv.org/abs/{arxiv_id} at https://huggingface.co/papers/submit, then link the paper from the model and dataset cards.",
        "awesome_list_line": f"[{title}](https://arxiv.org/abs/{arxiv_id})" + (f" [[code]]({code})" if code else ""),
        "awesome_list_pr_title": f'Add "{title}"',
        "reply_under_first_post": f"The full report is now on arXiv: https://arxiv.org/abs/{arxiv_id}",
    }
