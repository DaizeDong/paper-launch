---
name: "paper-launch"
description: "Launches a research paper on X, Reddit, HN, LinkedIn, Zhihu, Juejin and HF from one reviewed page. Use for “promote my new paper” or “把论文发到各个平台”。"
---

# paper-launch

Launch one research paper on every channel its readers use: per-platform copy, a de-AI pass whose
numbers, formulas and links are checked by code, a text-free banner, one review page, then one
command that posts everything the author approved, updates the author's site and code repository,
and asks search engines to index the paper page.

Reach companion files by address from [layout.json](../../layout.json), never by a path literal: `fleet_guards.runtime.layout(source_root=REPO)` gives `read_path`, `write_path` and `entries`; a launcher runs `python -m fleet_guards.layout_cli path <repo> <address>`.

Read [CONFIG.md](../../CONFIG.md) before setting up, checking or migrating configuration.

## Invariants

Reasons and rejected alternatives: [PHILOSOPHY.md](../../PHILOSOPHY.md).

1. Nothing is posted before the author approves the review page.
2. Every rewrite must keep the source's numbers, formulas and links, checked by code.
3. Follow each platform's own form instead of one template.
4. Links go in the main post, never only at the end or in a reply.
5. An owner-approved text is used verbatim, never regenerated; the review page marks it approved, verbatim.

## Inputs

The author writes `launches/<launch>/launch.json` in the companion (address `launch-spec`):

| Key | Meaning |
|---|---|
| `title`, `paper` | Paper title and the path of its Markdown source |
| `links` | `paper` (page URL), `pdf`, `code`, `model`, `data`; `paper` and `code` must appear in every main post |
| `authors`, `summary`, `date` | Disclosure line, one-sentence summary, launch date |
| `figures`, `hero_figure` | `[{"name", "png"}]`; copy refers to them as `[[fig:<name>]]` |
| `news_text`, `site_post`, `site_publication` | Optional site items: home news line, a ready post file, a publications entry (`file`, `entry`) |
| `repo_description`, `release_tag`, `citation`, `github` | Optional GitHub items; `github` overrides settings `/github` for this paper |
| `readme` | Optional README content (authors, affiliations, teaser, intro, four bullets, news, install, quickstart, predictors, measure, bibtex, license; `write: true` to replace the README) |
| `blog_source`, `blog_strip`, `zh_question`, `zh_blog_figures`, `zhihu_article` | Optional Chinese blog inputs: the English blog Markdown, extra line patterns to drop from it first (draft and status notes are always dropped), the question title, the figures to keep, and an existing Zhihu article to update |
| `zh_blog_file`, `copy_files` | Owner-approved texts kept under `approved/` in the launch folder: the Chinese blog, and per platform a JSON object of copy fields or Markdown whose `# ` line is the title (X posts split by `---` lines). They are used verbatim and only checked |

## Steps

All commands are `python skills/paper-launch/scripts/paper_launch.py <command> <launch>`. Run the
model steps under `credvault exec` (or any secret injector) so the gateway key named by
`/rewriter/key_env` exists only in the process environment.

| Step | Command | What it does |
|---|---|---|
| 1 | `plan` | Takes each platform in `copy_files` verbatim and only checks it; writes copy for every other platform in `/platforms`, de-AIs every text field, keeps the original where a rewrite changes a number, formula, link or figure placeholder, checks platform rules, writes `launch-copy`, renders the banners and the review page |
| 2 | read the page | Fix any red card by editing `copy.json`, then `review` to recheck and rebuild the page. Once `blog.md` exists, the Zhihu and Juejin cards show and check that file, the text those platforms post; with an approved blog the Juejin summary also comes from it |
| 3 | `approve` | Records the hash of the reviewed copy; later edits void the approval |
| 4 | `post` (`--dry-run` first) | Posts each approved platform through the author's logged-in Chrome at `/browser/cdp_url`, once; every attempt goes to `launch-log` |
| 5 | `site`, `github` (`--apply` to write) | Home news item, post and publications entry, then push; repository About, topics, a README in the short shape (checked, or generated from `readme`), CITATION.cff, llms.txt and a release, plus a README summary and FAQ draft |
| 5b | `zh-blog` | With `zh_blog_file` set, copies that approved blog verbatim and runs only the checks. Otherwise drops draft and status lines, translates the English blog in parallel chunks with the `/zh_blog/glossary` terms, checks each chunk (numbers, formulas, images, citations, dashes, half-width punctuation between Chinese characters), condenses it to a blog of about `/zh_blog/condense_ratio` with the listed figures and the key formulas, checks that no number is new, and writes `translation.md`, `blog.md` and a report; Zhihu and Juejin then post `blog.md` without its leading H1, under the title `/zh_blog/title_prefix` plus `zh_question` (or the platform copy's own title when `zh_question` is unset) |
| 6 | `geo` | Checks the Google Scholar `citation_*` tags, pings IndexNow, requests indexing and resubmits the sitemap in Search Console |
| 7 | `after-arxiv <id>` | Drafts the HF Daily Papers submission, awesome-list line and PR title, and the follow-up reply |

## Platform Rules the Adapters Encode

- **Login:** the X, Reddit and Hacker News adapters check for a logged-in form before typing and stop with "not logged in" when it is missing.
- **X:** the thread's first post carries the paper and code links; the first post is pinned. Every
  selector is scoped to the compose dialog, since the Home composer behind it reuses the same ids.
- **Reddit:** some subreddits accept the tag only at the end of the title (`Title [R]`); flair is required.
- **Hacker News:** the username comes from the logged-in session (it is case-sensitive), the story
  is found by its URL, and a duplicate or rejected submission stops before the first comment.
- **Zhihu:** formulas survive only a Markdown import, and that import needs hosted images, so the
  figures are uploaded first through a docx import of the same draft. The editor is emptied by
  selecting its contents directly and proven empty (no text, no images) before each import, every
  figure must have a zhimg URL, the image count and the first heading are checked once more
  before publishing, and `post --update` edits the article in `zhihu_article` and clicks 更新.
- **Juejin:** images go through the editor's upload button; tags must exist in Juejin's catalog
  (unknown copy tags fall back to LLM, 人工智能, 深度学习), and publishing needs a bound phone number.
- **GitHub README:** one short shape (header with badges and authors, Introduction with four
  bullets, News, Installation, Quickstart, optional Trained Predictors and Measure a New Model,
  Citation, License, at most one table); detail tables go to a reproduction guide in the code repository's docs folder.
- **Hugging Face:** Articles need a paid plan; the adapter writes a Post of at most 2,000 characters and stops when the account is over its post quota.
- **Xiaohongshu:** no adapter; the review page holds the copy and images to post by hand.

LinkedIn counts as posted only once the composer has closed.

An adapter that cannot tell whether a post went through logs `unclear` and stops for that platform;
check the platform before rerunning, since a duplicate public post is worse than a missing one.
