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
    # /compose/post opens a modal over Home, whose inline composer reuses the same test ids.
    dlg = page.locator('[role="dialog"]').filter(has=page.locator('[data-testid="tweetButton"]')).first
    if not dlg.locator('[data-testid="tweetTextarea_0"]').count():
        raise AdapterError("X compose dialog not found; log in to X in the browser first")
    for i, text in enumerate(posts):
        box = dlg.locator(f'[data-testid="tweetTextarea_{i}"]').first
        box.click()
        for j, line in enumerate(text.split("\n")):
            if line:
                page.keyboard.insert_text(line)
            if j < len(text.split("\n")) - 1:
                page.keyboard.press("Shift+Enter")
        img = (ctx.get("x_images") or {}).get(i)
        if img:
            # one file input per dialog; it attaches to the focused post
            box.click()
            dlg.locator('input[data-testid="fileInput"]').first.set_input_files(img)
            wait(4)
        if i < len(posts) - 1:
            dlg.locator('[data-testid="addButton"]').click()
            wait(1)
    dlg.locator('[data-testid="tweetButton"]').click()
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
    if not page.locator('textarea[name="title"]').count():
        raise AdapterError("not logged in to Reddit (no submit form); nothing was posted")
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
    page.goto("https://news.ycombinator.com/")
    wait(2)
    me = page.locator("a#me")
    if not me.count():
        raise AdapterError("not logged in to Hacker News")
    user = me.get_attribute("href").split("id=", 1)[1]  # usernames are case-sensitive; trust the session, not settings
    page.goto("https://news.ycombinator.com/submit")
    wait(3)
    form = page.locator('form:has(input[name="title"])')
    form.locator('input[name="title"]').fill(copy["title"])
    form.locator('input[name="url"]').fill(copy["url"])
    form.locator('input[type="submit"]').click()
    wait(5)
    if "item?id=" in page.url:
        raise AdapterError("HN already has this URL at " + page.url + "; nothing new was posted, the comment was not added")
    if "/newest" not in page.url:
        raise AdapterError("HN did not accept the submission: " + page.locator("body").inner_text()[:200])
    page.goto("https://news.ycombinator.com/submitted?id=" + user)
    wait(3)
    url = None
    for row in page.locator("tr.athing").all()[:5]:
        if row.locator("span.titleline > a").first.get_attribute("href") == copy["url"]:
            url = "https://news.ycombinator.com/item?id=" + row.get_attribute("id")
            break
    if not url:
        raise AdapterError("submitted, but the story was not found under " + user + "; check before retrying")
    if copy.get("comment"):
        page.goto(url)
        wait(3)
        box = page.locator('form[action="comment"] textarea[name="text"]')
        if box.count():
            box.fill(copy["comment"])
            page.locator('form[action="comment"] input[type="submit"]').click()
            wait(3)
        else:
            ctx["notes"].append("hn: " + url + " has no comment box (story dead or account restricted); the comment was not posted")
    return url


# ---------- Hugging Face Post ----------
def post_hf(page, copy, ctx):
    """New Post dialog on /posts: a native <dialog open> holding a form with textarea[name=content]
    (maxlength 2000), one image input and a submit button that stays disabled while the account is
    over its post quota (the dialog then shows "You have exceeded your post quotas ...")."""
    page.goto("https://huggingface.co/posts")
    wait(4)
    page.get_by_role("button", name=re.compile(r"New\s*Post")).first.click()
    wait(2)
    d = page.locator("dialog[open]").first
    quota = d.get_by_text(re.compile(r"exceeded your post quota", re.I))
    if quota.count():
        raise AdapterError("Hugging Face post quota exceeded: " + quota.first.inner_text().strip())
    box = d.locator("textarea[name=content]")
    box.fill(copy["text"])
    if box.input_value() != copy["text"]:
        raise AdapterError("the HF editor did not take the full text (limit 2,000 characters)")
    img = ctx.get("hero_image")
    if img:
        d.locator("input[type=file]").first.set_input_files(img)
        for _ in range(30):
            wait(1)
            if d.locator("img[src*='cdn-uploads.huggingface.co']").count():
                break
        else:
            raise AdapterError("the HF image upload did not finish; not posted")
    btn = d.locator("button[type=submit]")
    if btn.is_disabled():
        raise AdapterError("the HF Post button is disabled (post quota or empty form); not posted")
    btn.click()
    for _ in range(20):
        wait(1)
        if re.search(r"huggingface\.co/posts/[^/?#]+/\d+", page.url):
            return page.url
    raise AdapterError("submitted, but no post URL appeared; check the profile before retrying")


# ---------- Juejin ----------
def post_juejin(page, copy, ctx):
    """With launch.json juejin_draft set (the editor URL of the published article), the article is
    replaced in place: same figures upload, then 更新 and 确定并更新; Juejin reviews it again."""
    existing = ctx["spec"].get("juejin_draft")
    page.goto(existing or "https://juejin.cn/editor/drafts/new")
    wait(6)
    if existing:
        page.evaluate("() => document.querySelector('.CodeMirror').CodeMirror.setValue('')")
        wait(1)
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
    wait(2)
    if page.evaluate("() => document.querySelector('.CodeMirror').CodeMirror.getValue()") != body:
        raise AdapterError("editor content differs from the body; not published")
    page.locator("input.title-input, input[placeholder*='标题']").first.fill(copy["title"])
    wait(3)
    if existing:  # the published article keeps its category and tags; only the summary is refreshed
        page.get_by_role("button", name="更新", exact=True).first.click()
        wait(2)
        pop = page.locator("[class*=publish-popup]").first
        pop.locator("textarea").first.fill(copy.get("summary", "")[:100])
        btn = pop.get_by_role("button", name="确定并更新")
        wait(2)
        if not btn.is_enabled():
            raise AdapterError("确定并更新 is disabled")
        btn.click()
        wait(8)
        return existing
    page.get_by_role("button", name="发布").first.click()
    wait(2)
    pop = page.locator("[class*=publish-popup]").first
    pop.get_by_text(copy.get("category", "人工智能"), exact=True).first.click()
    picked = []  # Juejin only accepts tags from its own catalog; a free-form tag has no option
    for tag in list(dict.fromkeys(copy.get("tags", []) + ["LLM", "人工智能", "深度学习"])):
        if len(picked) == 3:
            break
        pop.locator(".byte-select__content-wrap").first.click()
        page.keyboard.type(tag, delay=30)
        texts = []
        for _ in range(8):
            wait(0.5)
            texts = [t.strip() for t in page.locator(".byte-select-option:visible").all_inner_texts()]
            if texts:
                break
        if tag in texts:
            page.locator(".byte-select-option:visible").nth(texts.index(tag)).click()
            picked.append(tag)
        else:  # an unmatched search stays in the box; Backspace on an empty box would drop a picked tag
            for _ in tag:
                page.keyboard.press("Backspace")
        wait(0.6)
    if not picked:
        raise AdapterError("no Juejin tag matched; the publish button stays disabled")
    pop.locator("textarea").first.fill(copy.get("summary", "")[:100])
    btn = pop.get_by_role("button", name="确定并发布")
    wait(2)  # the button enables a moment after the last field changes
    if not btn.is_enabled():
        raise AdapterError("确定并发布 is disabled: category, tag or summary missing")
    btn.click()
    wait(6)
    if "/published" not in page.url:
        raise AdapterError("publish did not finish (an unbound phone number blocks publishing)")
    return "https://juejin.cn/published"


# ---------- Zhihu ----------
_ZH_SELECT_ALL = """() => { const e = document.querySelector('[contenteditable=true]'); e.focus();
  const r = document.createRange(); r.selectNodeContents(e);
  const s = getSelection(); s.removeAllRanges(); s.addRange(r); }"""
_ZH_STATE = "() => { const e = document.querySelector('[contenteditable=true]'); return [e.innerText.trim().length, e.querySelectorAll('img').length]; }"
_ZH_IMGS = "() => Array.from(document.querySelectorAll('[contenteditable=true] img')).map(i => i.getAttribute('data-original') || i.getAttribute('data-actualsrc') || i.src)"


def _zhihu_import(page, path):
    """A previous import can leave the 导入 menu open, and the toolbar overflows narrow windows, so use
    the menu item when it already shows and open the menu with a DOM click otherwise."""
    item = page.get_by_text("导入文档").locator("visible=true")
    if not item.count():
        page.get_by_role("button", name="导入").first.evaluate("b => b.click()")
        wait(1)
    item.first.click()
    wait(2)
    page.locator("[role=dialog] input[type=file], .Modal input[type=file]").first.set_input_files(str(path))


def _zhihu_clear(page):
    """Empty the editor and prove it: a failed clear once appended a new body to the old one.
    Keyboard select-all stops at figure blocks, so the editor's contents are selected directly."""
    for _ in range(5):
        page.evaluate(_ZH_SELECT_ALL)
        wait(0.3)
        page.keyboard.press("Backspace")
        wait(1.5)
        chars, imgs = page.evaluate(_ZH_STATE)
        if chars < 5 and imgs == 0:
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
            found = page.evaluate(_ZH_IMGS)
            if len(found) >= len(names) and all("zhimg.com" in u for u in found):
                break
        if len(found) < len(names) or not all("zhimg.com" in u for u in found):
            raise AdapterError("figure upload did not finish")
        urls = dict(zip(names, found))
    _zhihu_clear(page)
    body = re.sub(r"\[\[fig:([\w-]+)\]\]", lambda m: f"![]({urls.get(m.group(1), '')})", copy["body"])
    md = work / "zhihu_article.md"
    md.write_text(body, encoding="utf-8", newline="\n")
    _zhihu_import(page, md)
    want = len(re.findall(r"!\[[^\]]*\]\([^)]+\)", body))  # uploaded placeholders plus images already hosted
    imgs = 0
    for _ in range(60):
        wait(2)
        imgs = page.evaluate(_ZH_STATE)[1]
        if imgs >= want:
            break
    wait(4)
    imgs = page.evaluate(_ZH_STATE)[1]
    if imgs != want:
        raise AdapterError(f"editor holds {imgs} images, expected {want}; not published")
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
    page.get_by_role("button", name="更新" if existing else "发布", exact=True).last.click()
    wait(5)
    if existing:  # an update stays on the /edit URL; the proof is the live article carrying the new text
        page.goto(existing)
        wait(6)
        probe = next((l.strip() for l in body.splitlines() if len(l.strip()) > 30 and not l.startswith(("!", "$", "#", "|"))), "")[:30]
        if probe and probe not in page.inner_text("body"):
            raise AdapterError("clicked 更新 but the live article does not show the new text; check it")
        return existing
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
    # the feed also carries hidden video-player [role=dialog] nodes; only the open composer counts
    btns = page.locator("dialog[open] button").locator("visible=true")
    for i in range(btns.count()):
        if re.fullmatch(r"(发布|发帖|Post|动态|发动态)", (btns.nth(i).inner_text() or "").strip()):
            if not btns.nth(i).is_enabled():
                raise AdapterError("post button is disabled in the composer")
            btns.nth(i).click()
            break
    else:
        raise AdapterError("post button not found in the composer")
    wait(10)
    if page.locator("dialog[open] [contenteditable=true]").count():
        raise AdapterError("composer still open after clicking post; check LinkedIn before rerunning")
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


def citation_check(url, arxiv_id=None):
    """Missing Google Scholar tags on the paper page; with an arXiv ID, citation_arxiv_id too."""
    html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
    need = ["citation_title", "citation_author", "citation_publication_date", "citation_pdf_url"] + (["citation_arxiv_id"] if arxiv_id else [])
    return [n for n in need if f'name="{n}"' not in html]


def search_console(page, site_url, page_url):
    """Request indexing for one URL and resubmit sitemap.xml in Google Search Console."""
    rid = urllib.request.quote(site_url, safe="")
    page.set_viewport_size({"width": 1400, "height": 1000})  # a narrow headless window hides the header search box
    page.goto(f"https://search.google.com/search-console?resource_id={rid}")
    wait(5)
    box = page.locator("input[type=text]").locator("visible=true").first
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
        d = page.locator("[role=dialog]").locator("visible=true")
        t = " ".join(d.all_inner_texts()) if d.count() else ""  # the answer shows in a dialog
        for key, val in (("已请求编入索引", "requested"), ("Indexing requested", "requested"), ("配额", "quota"), ("quota", "quota"),
                         ("出了点问题", "google-error, retry later"), ("went wrong", "google-error, retry later")):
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
