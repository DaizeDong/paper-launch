"""After the launch: follow-up actions on posts that already exist, and a sweep of every public page for stale text.

A follow-up file (JSON, kept under the launch's approved/ folder because the author approves it) is a list of actions:
    {"kind": "x-reply", "to": "<post URL>", "text": "..."}
    {"kind": "hf-paper-comment", "text": "..."}            # on huggingface.co/papers/<arxiv_id>
    {"kind": "linkedin", "text": "..."}                    # a new LinkedIn post
    {"kind": "edit", "platform": "hf-post" | "reddit", "url": "<post URL>", "replace": [["old", "new"], ...]}
    {"kind": "edit", "platform": "linkedin", "match": "<text only that post has>", "replace": [...]}
Each `old` must occur exactly once in the live text, or the action stops before saving.
"""
import re
import time

from adapters import AdapterError, post_linkedin


def wait(s):
    time.sleep(s)


def _type_lines(page, text):
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line:
            page.keyboard.insert_text(line)
        if i < len(lines) - 1:
            page.keyboard.press("Shift+Enter")


def apply_replace(old, pairs):
    new = old
    for a, b in pairs:
        if new.count(a) != 1:
            raise AdapterError(f"'{a[:40]}' occurs {new.count(a)} times in the live text; not saved")
        new = new.replace(a, b)
    return new


def x_reply(page, act, ctx):
    page.goto(act["to"])
    wait(7)
    box = page.locator('[data-testid="tweetTextarea_0"]').first
    box.click()
    wait(1)
    _type_lines(page, act["text"])
    wait(1)
    page.locator('[data-testid="tweetButtonInline"]').first.click()
    wait(8)
    handle = ctx["settings"]["author"].get("handles", {}).get("x")
    page.goto(act["to"])
    wait(7)
    head = act["text"].split("\n")[0][:30]
    for a in page.locator("article").all()[:12]:
        if head in a.inner_text() and (not handle or handle in a.inner_text()):
            href = a.locator("time").first.locator("xpath=..").get_attribute("href")
            return "https://x.com" + href
    raise AdapterError("reply sent, but it was not found under the post; check X before rerunning")


def hf_paper_comment(page, act, ctx):
    url = f"https://huggingface.co/papers/{ctx['spec']['arxiv_id']}"
    page.goto(url)
    wait(6)
    head = act["text"].split("\n")[0][:30]
    if head in page.inner_text("body"):
        return url  # already there
    box = page.locator("textarea:visible").last
    box.click()
    box.fill(act["text"])
    page.get_by_role("button", name="Comment", exact=True).last.click()
    wait(6)
    page.goto(url)
    wait(6)
    if head not in page.inner_text("body"):
        raise AdapterError("comment not visible on the paper page after posting")
    return url


def linkedin(page, act, ctx):
    page.goto("https://www.linkedin.com/feed/")
    wait(5)
    if "login" in page.url or "authwall" in page.url:
        raise AdapterError("LinkedIn session expired; the author logs in once (pw-login) and the action reruns")
    return post_linkedin(page, {"text": act["text"]}, ctx)


def edit_hf_post(page, act, ctx):
    page.goto(act["url"])
    wait(6)
    page.get_by_role("button", name="Post actions").first.click()
    wait(2)
    page.get_by_text("Edit", exact=True).first.click()
    wait(3)
    ta = page.locator("textarea:visible").first
    ta.fill(apply_replace(ta.input_value(), act["replace"]))
    wait(1)
    page.get_by_role("button", name="Update", exact=True).first.click()
    wait(6)
    return act["url"]


def edit_reddit(page, act, ctx):
    """The new Reddit editor is a Markdown textarea in the post; a sub ban shows "You can't do that while banned"."""
    page.goto(act["url"])
    wait(8)
    page.locator("shreddit-post-overflow-menu").first.click()
    wait(2)
    page.get_by_text("Edit post body", exact=True).locator("visible=true").first.click()
    wait(6)
    tas = page.locator("textarea")
    marker = act["replace"][0][0]
    ta = next((tas.nth(i) for i in range(tas.count()) if marker in (tas.nth(i).input_value() or "")), None)
    if ta is None:
        raise AdapterError("post editor holding the text was not found")
    ta.fill(apply_replace(ta.input_value(), act["replace"]))
    ta.press("End")
    page.keyboard.type(" ")
    page.keyboard.press("Backspace")
    page.get_by_role("button", name="Save", exact=True).locator("visible=true").first.click()
    wait(6)
    if page.get_by_text(re.compile("while banned", re.I)).count():
        raise AdapterError("Reddit refused the edit: this account is banned in the subreddit")
    return act["url"]


def github_social_preview(page, act, ctx):
    """{"kind": "github-social-preview", "repo": "owner/name", "image": "<local png, 1280 x 640>"}.
    GitHub has no API for it; the browser must be logged in as the repository owner."""
    page.goto(f"https://github.com/{act['repo']}/settings")
    wait(5)
    if "/login" in page.url or not page.get_by_text("Social preview", exact=True).count():
        raise AdapterError("this browser is not logged in to GitHub as the repository owner; the owner logs in once and the action reruns")
    page.get_by_text("Social preview", exact=True).first.scroll_into_view_if_needed()
    page.locator("input[type=file]").first.set_input_files(act["image"])  # the hidden input behind Edit > Upload an image
    for _ in range(30):
        wait(1)
        if page.get_by_text(re.compile(r"(Repository image|social preview).*(updated|saved)", re.I)).count() or \
                page.locator("img[src*='repository-images.githubusercontent.com']").count():
            return f"https://github.com/{act['repo']}"
    raise AdapterError("upload did not confirm; check Settings > Social preview")


_LI_SELECT = """([needle]) => {
  const ed = document.querySelector('[contenteditable=true]'); if (!ed) return 'no editor';
  const w = document.createTreeWalker(ed, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const i = n.data.indexOf(needle); if (i >= 0) {
    ed.focus(); const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + needle.length);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r); return 'ok'; } }
  return 'not found'; }"""


def edit_linkedin(page, act, ctx):
    """{"kind": "edit", "platform": "linkedin", "match": "<text only that post has>", "replace": [...]}.
    Opens the author's activity page, finds the post by `match`, Edit post, then selects each old
    text in the editor and types the new one (each old text must sit inside one text node)."""
    page.goto("https://www.linkedin.com/in/me/recent-activity/all/")
    wait(8)
    if "login" in page.url or "authwall" in page.url:
        raise AdapterError("LinkedIn session expired; the author logs in once and the action reruns")
    post = None
    for _ in range(6):
        cands = page.locator("[role=listitem]").filter(has_text=act["match"])  # class names are hashed; one listitem per post
        if cands.count():
            post = cands.first
            break
        page.evaluate("window.scrollBy(0, 3000)")
        wait(2)
    if post is None:
        raise AdapterError("post with the match text not found on the activity page")
    post.locator("button[aria-label*='control menu' i], button[aria-label*='控制菜单']").first.click()
    wait(2)
    page.get_by_text(re.compile(r"^(Edit post|编辑动态|编辑帖子)$")).locator("visible=true").first.click()
    wait(4)
    text = page.locator("[contenteditable=true]").first.inner_text()
    for a, b in act["replace"]:
        if text.count(a) != 1:
            raise AdapterError(f"'{a[:40]}' occurs {text.count(a)} times in the post; not saved")
        res = page.evaluate(_LI_SELECT, [a])
        if res != "ok":
            raise AdapterError(f"could not select '{a[:40]}' in the editor ({res}); not saved")
        page.keyboard.insert_text(b)
        wait(1)
    new = page.locator("[contenteditable=true]").first.inner_text()
    if any(b not in new for _, b in act["replace"]):
        raise AdapterError("editor text does not hold the replacement; not saved")
    page.get_by_role("button", name=re.compile(r"^(Save|保存)$")).locator("visible=true").last.click()
    wait(6)
    return "https://www.linkedin.com/in/me/recent-activity/all/"


EDITORS = {"hf-post": edit_hf_post, "reddit": edit_reddit, "linkedin": edit_linkedin}
ACTIONS = {"x-reply": x_reply, "hf-paper-comment": hf_paper_comment, "linkedin": linkedin,
           "github-social-preview": github_social_preview,
           "edit": lambda page, act, ctx: EDITORS[act["platform"]](page, act, ctx)}


def action_key(name, i, act):
    return f"followup:{name}:{i}:{act['kind']}" + (f":{act['platform']}" if act.get("platform") else "")


# ---------------- stale sweep ----------------
def pdf_text(url):
    import io
    import urllib.request
    from pypdf import PdfReader
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (paper-launch stale sweep)"})
    data = urllib.request.urlopen(req, timeout=60).read()
    return " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages[:3])  # the byline is on page 1


def stale_sweep(page, urls, patterns, allow):
    """Open each public URL in the logged-in browser and report every match of a stale pattern,
    minus matches whose surrounding text matches an allow pattern (the still-correct wordings)."""
    out = []
    bctx = page.context
    for u in urls:
        pg = None
        try:
            if re.search(r"\.pdf$|/pdf/", u):  # a PDF crashes a headless tab; read its text directly
                text = pdf_text(u)
            else:
                pg = bctx.new_page()  # a fresh tab per page, so one crash does not spoil the rest
                pg.goto(u, timeout=60000)
                wait(7)
                if re.search(r"authwall|uas/login|/login\b", pg.url):
                    out.append({"url": u, "error": "login wall; log in and rerun"})
                    continue
                text = pg.inner_text("body")
            text = re.sub(r"\s+", " ", text)
        except Exception as e:
            out.append({"url": u, "error": str(e)[:120]})
            continue
        finally:
            if pg is not None:
                try:
                    pg.close()
                except Exception:
                    pass
        hits = []
        for p in patterns:
            # a pattern is a regex (the shared allow list applies) or {"re", "allow"} with its own allow list
            rx, al = (p["re"], p.get("allow", [])) if isinstance(p, dict) else (p, allow)
            for m in re.finditer(rx, text):
                ctx = text[max(0, m.start() - 80):m.end() + 60]
                wide = text[max(0, m.start() - 400):m.end() + 100]  # a scope word can sit a sentence or two earlier
                if not any(re.search(a, wide) for a in al):
                    hits.append(ctx)
        out.append({"url": u, "hits": hits})
    return out
