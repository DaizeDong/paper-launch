"""Per-platform copy for one paper: generate, de-AI, and check fidelity in code.

The model writes; code decides whether its text may stand. A rewrite that adds a number, drops a
link or changes a formula is rejected and the previous version is kept with a flag.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

PLATFORMS = ["x", "reddit", "hn", "linkedin", "zhihu", "juejin", "hf", "xiaohongshu"]
CHINESE = {"zhihu", "juejin", "xiaohongshu"}

RULES = {
    "x": ("A thread of 4 to 10 posts in English. Post 1 states the question and the headline numbers and "
          "MUST contain the paper link and the code link. Every post fits 280 characters, counting each URL as 23. "
          'Return {"posts": ["...", "..."]}.'),
    "reddit": ("A self post for r/{subreddit} in English. Title is the paper title followed by a space and the "
               "tag [R] at the END of the title (the subreddit's title check rejects a leading tag). Body in Markdown: "
               "the question, why it matters, method, findings as a short list, one open question for discussion, "
               "then all links, then a one-line disclosure that the poster is an author. "
               'Return {"title": "...", "body": "..."}.'),
    "hn": ("A Hacker News submission: title of at most 80 characters, plain, no hype words; url is the paper page. "
           "Also a first comment from the author in plain English, 3 to 5 short paragraphs, links included. "
           'Return {"title": "...", "url": "...", "comment": "..."}.'),
    "linkedin": ("A LinkedIn post in English, 120 to 220 words: what was asked, what was found with the key numbers, "
                 "then each link on its own line, then the coauthors and affiliations. No hashtags, no emoji. "
                 'Return {"text": "..."}.'),
    "zhihu": ("知乎专栏文章，中文。先用两三句话直接回答标题里的问题，再按论文结构讲方法、实验和结论，数字和公式（$...$、$$...$$）"
              "与论文完全一致。在合适位置单独一行放图片占位符 [[fig:<图名>]]，图名只能用给定列表里的。"
              "文末单独几行放论文、代码等链接。"
              '返回 {"title": "...", "body": "..."}。'),
    "juejin": ("掘金技术文章，中文。开头一段引用块列出首发地址、PDF、代码、预测器和数据链接以及作者，然后按问题、方法、实验、结论展开，"
               "数字和公式与论文一致；在合适位置单独一行放 [[fig:<图名>]]。另给 100 字以内的摘要和 3 个掘金已有的标签（如 LLM、AIGC、人工智能、深度学习、机器学习，不要自造标签）。"
               '返回 {"title": "...", "summary": "...", "tags": ["..."], "body": "..."}。'),
    "hf": ("A Hugging Face Post in English, under 1,800 characters: the question, the method in two sentences, "
           "3 to 4 findings as dash bullets with numbers, then the links each on its own line. "
           'Return {"text": "..."}.'),
    "xiaohongshu": ("小红书笔记，中文，学术介绍的口吻，不写生活化的开头。标题 20 字以内。正文 300 到 500 字：一句论文标题，"
                    "一个问题句，方法两三句，3 到 4 条编号结论，最后几行直接放论文和代码链接。另给 5 个话题标签和要配的图名（最多 5 个）。"
                    '返回 {"title": "...", "text": "...", "tags": ["#..."], "images": ["..."]}。'),
}

DEAI_EN = ("You are the author, editing your own announcement so it reads as written by the researcher. Remove "
           "signposting, announcement lines, contrast frames ('not X but Y', 'rather than'), colon-led 'Claim: "
           "explanation' constructions and hype words. Vary sentence length. Keep the same term for the same thing. "
           "Never change, add or drop a number, model name, term, author, affiliation, formula or URL; keep each URL "
           "and each line break around URLs as given. Output only the rewritten text.")
DEAI_ZH = ("你是论文作者，在改自己写的介绍稿，让它读起来像研究者本人写的中文。去掉旁白和预告句、「不是X而是Y」一类对比框架、"
           "冒号引出的解释、总结式和拔高式收尾、翻译腔；句子长短自然交错，同一对象用同一说法。"
           "绝对不能改动、增删任何数字、模型名、术语、公式（$...$ 内容逐字保留）、链接和以 [[fig: 开头的占位行。"
           "只输出改好的全文。")

URL = re.compile(r"https?://[^\s)>\]}\"']+")
MATH = re.compile(r"\$\$.+?\$\$|\$[^$\n]+\$", re.S)
NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*%?")


class RewriterError(RuntimeError):
    pass


def numbers(text):
    """Numbers outside URLs and formulas, normalized so 14,000 and 14000 match."""
    text = MATH.sub(" ", URL.sub(" ", text))
    return {n.replace(",", "") for n in NUM.findall(text)}


def call_model(rewriter, system, user, environ=os.environ):
    """One completion from the configured rewriter; tries each model in order on rate limits."""
    if rewriter["kind"] == "llmcall":
        from llmcall import call
        r = call(system + "\n\n" + user, mode="judge", timeout=900)
        if not r or not r.text:
            raise RewriterError("llmcall returned no text: " + str(getattr(r, "error", "") or ""))
        return r.text
    key = environ.get(rewriter.get("key_env") or "")
    if not rewriter.get("base_url") or not rewriter.get("models") or not key:
        raise RewriterError("openai-compatible rewriter needs base_url, models and the key in " + str(rewriter.get("key_env")))
    last = None
    for model in rewriter["models"]:
        body = {"model": model, "max_tokens": 32000, "temperature": 0.4,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        for attempt in range(3):
            req = urllib.request.Request(rewriter["base_url"].rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=900) as resp:
                    data = json.load(resp)
                if data.get("choices"):
                    return data["choices"][0]["message"]["content"]
                last = "no choices"
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code}"
                if e.code in (429, 503):
                    break  # next model
            except Exception as e:  # network
                last = f"{model}: {type(e).__name__}"
            time.sleep(5 * (attempt + 1))
    raise RewriterError("every model failed; last: " + str(last))


def parse_json(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def authors_line(spec):
    """The disclosure line for copy and drafts; never for arXiv. With launch.json show_affiliations
    false it is plain names, so no platform copy names an institution."""
    if spec.get("show_affiliations", True) is False:
        import arxiv_steps
        return arxiv_steps.arxiv_authors(spec)
    if spec.get("authors"):
        return spec["authors"]
    return ", ".join(a["name"] + (f" ({', '.join(a['affiliations'])})" if a.get("affiliations") else "")
                     for a in spec.get("author_list") or [])


def brief(spec, paper_text):
    links = "\n".join(f"- {k}: {v}" for k, v in spec.get("links", {}).items())
    figs = ", ".join(f["name"] for f in spec.get("figures", []))
    who = ("Authors (never name an institution or affiliation): " if spec.get("show_affiliations", True) is False
           else "Authors and affiliations: ") + authors_line(spec)
    return (f"Paper title: {spec['title']}\n{who}\n"
            f"Links (use exactly):\n{links}\nFigure names: {figs or '(none)'}\n\n"
            f"Paper source (Markdown):\n{paper_text[:60000]}")


def generate(platform, spec, paper_text, rewriter, settings):
    rule = RULES[platform].replace("{subreddit}", settings.get("reddit_subreddit", "MachineLearning"))
    system = ("You write launch copy for a research paper. Use only facts, numbers and formulas that appear in the "
              "paper source; never invent results. " + rule + " Return only the JSON object.")
    return parse_json(call_model(rewriter, system, brief(spec, paper_text)))


TEXT_FIELDS = {"x": ["posts"], "reddit": ["body"], "hn": ["comment"], "linkedin": ["text"], "zhihu": ["body"],
               "juejin": ["body"], "hf": ["text"], "xiaohongshu": ["text"]}


def fidelity(before, after, paper_text):
    """Problems a rewrite introduced: numbers not in the paper, dropped URLs, changed formulas."""
    problems = []
    allowed = numbers(paper_text) | numbers(before)
    extra = sorted(numbers(after) - allowed)
    if extra:
        problems.append("numbers not in the paper: " + ", ".join(extra[:8]))
    lost = [u for u in URL.findall(before) if u not in after]
    if lost:
        problems.append("dropped links: " + ", ".join(lost[:4]))
    if sorted(MATH.findall(before)) != sorted(MATH.findall(after)):
        problems.append("formulas changed")
    if before.count("[[fig:") != after.count("[[fig:"):
        problems.append("figure placeholders changed")
    return problems


def deai(platform, copy, paper_text, rewriter):
    """De-AI each text field; keep the original field and record why when the rewrite fails a check."""
    system = DEAI_ZH if platform in CHINESE else DEAI_EN
    notes = []
    for field in TEXT_FIELDS[platform]:
        value = copy.get(field)
        items = value if isinstance(value, list) else [value]
        out = []
        for i, text in enumerate(items):
            if not text:
                out.append(text)
                continue
            try:
                new = call_model(rewriter, system, text).strip()
            except RewriterError as e:
                notes.append(f"{field}[{i}]: de-AI skipped ({e})")
                out.append(text)
                continue
            bad = fidelity(text, new, paper_text)
            if bad:
                notes.append(f"{field}[{i}]: kept the original, rewrite failed checks: " + "; ".join(bad))
                out.append(text)
            else:
                out.append(new)
        copy[field] = out if isinstance(value, list) else out[0]
    return notes


def x_len(text):
    return len(URL.sub("x" * 23, text))


def rules_check(platform, copy, spec, paper_text):
    """Platform rules and the source-number check on the final copy."""
    problems = []
    links = spec.get("links", {})
    must = [links[k] for k in ("paper", "code") if links.get(k)]
    if platform == "x":
        posts = copy.get("posts") or []
        if not posts:
            problems.append("no posts")
        else:
            missing = [u for u in must if u not in posts[0]]
            if missing:
                problems.append("first post lacks links: " + ", ".join(missing))
            long = [i + 1 for i, p in enumerate(posts) if x_len(p) > 280]
            if long:
                problems.append("posts over 280: " + ", ".join(map(str, long)))
    if platform == "reddit" and not re.search(r"\[[A-Z]\]\s*$", copy.get("title", "")):
        problems.append("title must end with a tag such as [R]")
    if platform == "hn" and len(copy.get("title", "")) > 80:
        problems.append("title over 80 characters")
    if platform in ("reddit", "linkedin", "zhihu", "juejin", "hf", "xiaohongshu"):
        field = {"reddit": "body", "linkedin": "text", "zhihu": "body", "juejin": "body", "hf": "text", "xiaohongshu": "text"}[platform]
        missing = [u for u in must if u not in (copy.get(field) or "")]
        if missing:
            problems.append("body lacks links: " + ", ".join(missing))
    joined = json.dumps(copy, ensure_ascii=False)
    if re.search("[–—]", MATH.sub(" ", joined)):
        problems.append("contains an en or em dash; write ranges as 'to' and split dashed clauses")
    extra = sorted(numbers(joined) - numbers(paper_text) - numbers(json.dumps(spec, ensure_ascii=False)))
    if extra:
        problems.append("numbers not found in the paper: " + ", ".join(extra[:8]))
    return problems


# ---------------- Chinese blog: translate, check, condense ----------------
CJK_HALF = re.compile(r"[一-鿿][,;:!?][一-鿿]")
IMAGE = re.compile(r"^!\[[^\]]*\]\([^)]+\)", re.M)
REF = re.compile(r"\[\d+(?:,\s*\d+)*\]")

TRANSLATE = ("把下面这段英文论文博客忠实翻译成中文。要求：自然的中文，不要翻译腔；术语按下表统一：{glossary}；"
             "方法名、模型名、数据集名保留英文；$...$ 和 $$...$$ 内的数学逐字保留；保留 Markdown 结构、图片行、[n] 引用和所有网址；"
             "图注开头的 **Figure N.** 写成 **图 N.**，表注 **Table N.** 写成 **表 N.**；不用破折号；中文之间用全角标点。只输出译文。")
CONDENSE = ("把下面这篇中文论文博客压缩成一篇面向技术读者的中文博客，长度约为原文的 {ratio:.0%}。要求：保留开头的信息块（链接和作者）；"
            "按原文的章节顺序，用简短、不编号的二级标题；只保留这些图：{figures}，每张图一行简短图注，按出现顺序重新编号为图 1、图 2；"
            "保留最关键的 {formulas} 个展示公式，数学逐字照抄；删去参考文献列表和所有 [n] 引用；结尾用一两句话指向论文和代码链接。"
            "禁止：「不是……而是……」句式、旁白和预告句、冒号引出的论断、破折号、半角标点夹在中文之间；不得出现原文没有的数字。只输出正文 Markdown。")


STATUS_LINE = (r"(?mi)^[ \t>]*[*_]*\s*(?:(?:draft|preprint|work in progress|under review)\b[^\n]{0,80}"
               r"|(?:初稿|草稿|预印本|未发表|尚未发表)[^\n]{0,40})[*_]*[ \t]*\n?")


def strip_status(md):
    """Drop status notes such as a draft notice, in English or Chinese, so they never reach readers."""
    return re.sub(STATUS_LINE, "", md)


def load_approved(platform, path):
    """Owner-approved copy for one platform, used verbatim: a JSON object of the copy fields, or
    Markdown/text whose first '# ' line is the title; an X thread separates posts with '---' lines."""
    raw = open(path, encoding="utf-8").read()
    if str(path).endswith(".json"):
        return json.loads(raw)
    title = None
    m = re.match(r"\s*# (.+)\n", raw)
    if m:
        title, raw = m.group(1).strip(), raw[m.end():]
    if platform == "x":
        return {"posts": [p.strip() for p in re.split(r"(?m)^---\s*$", raw) if p.strip()]}
    copy = {TEXT_FIELDS[platform][0]: raw.strip()}
    if title:
        copy["title"] = title
    return copy


def split_chunks(md, limit):
    """Split at level-2 headings into chunks of at most `limit` characters (a longer section stays whole)."""
    md = re.split(r"\n## References\b", md)[0]
    parts = re.split(r"(?m)^(?=## )", md)
    chunks, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) > limit:
            chunks.append(cur)
            cur = ""
        cur += p
    if cur.strip():
        chunks.append(cur)
    return chunks


def strip_fence(text):
    return re.sub(r"^```(?:markdown|md)?\s*\n|\n```\s*$", "", text.strip())


def zh_problems(src, out, condensed=False):
    """Fidelity of a Chinese version against its source; condensed output may drop content but not invent it."""
    problems = []
    if condensed:
        extra = sorted(numbers(out) - numbers(src))
        if extra:
            problems.append("numbers not in the source: " + ", ".join(extra[:8]))
        lost_math = [m for m in MATH.findall(out) if m not in src]
        if lost_math:
            problems.append("formulas not in the source: " + "; ".join(m[:40] for m in lost_math[:3]))
    else:
        missing = sorted(numbers(src) - numbers(out))
        if missing:
            problems.append("numbers missing: " + ", ".join(missing[:8]))
        if sorted(MATH.findall(src)) != sorted(MATH.findall(out)):
            problems.append("formulas changed")
        if len(IMAGE.findall(src)) != len(IMAGE.findall(out)):
            problems.append("image lines changed")
        if len(REF.findall(src)) != len(REF.findall(out)):
            problems.append("citation count changed")
    if re.search("[–—]", MATH.sub(" ", out)):
        problems.append("contains a dash")
    if CJK_HALF.search(out):
        problems.append("half-width punctuation between Chinese characters")
    return problems


def translate(md, rewriter, glossary, limit=9000, workers=6):
    """Translate chunk by chunk in parallel; returns (translation, problems per chunk)."""
    from concurrent.futures import ThreadPoolExecutor
    gl = "；".join(f"{k} → {v}" for k, v in glossary.items()) or "（无）"
    system = TRANSLATE.format(glossary=gl)
    chunks = split_chunks(md, limit)

    def one(chunk):
        out = strip_fence(call_model(rewriter, system, chunk))
        return out, zh_problems(chunk, out)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(one, chunks))
    return "\n\n".join(r[0] for r in results), {i + 1: r[1] for i, r in enumerate(results) if r[1]}


def condense(translation, rewriter, figures, ratio=0.4, formulas=3):
    system = CONDENSE.format(ratio=ratio, figures="、".join(figures) or "（全部）", formulas=formulas)
    out = strip_fence(call_model(rewriter, system, translation))
    return out, zh_problems(translation, out, condensed=True)
