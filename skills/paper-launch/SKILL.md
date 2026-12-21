---
name: "paper-launch"
description: "Launches a research paper on X, Reddit, HN, LinkedIn, Zhihu, Juejin and HF from one reviewed page. Use for “promote my new paper” or “把论文发到各个平台”。"
---

# paper-launch

Launch one research paper on every channel its readers use, and check it before each release: a
protected paragraph polish, the printed font size of figures and tables, and one release check that
runs the paper's own build and checks in order, ending with a typeset check of the built pages. Then per-platform copy, a de-AI pass whose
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
6. No new arXiv version leaves before a clean number audit of the current sources, and the browser walk stops before the final Submit unless `--submit` is given.
7. Polish sends only unit text to a model, never structure, lead-ins or frozen paragraphs; a unit that fails the fidelity gate keeps its original, and the source is replaced only with `--apply` after the author has read the diff.
8. The arXiv Authors field holds author names only, never affiliations, footnote numbers or markers; the audit fails otherwise.
9. arXiv steps log in by themselves when the browser is logged out and `ARXIV_USERNAME` and `ARXIV_PASSWORD` are set (pass them from the credential store, for example `credvault exec --env ARXIV_PASSWORD=cv://<id>/password`).

## Inputs

The author writes `launches/<launch>/launch.json` in the companion (address `launch-spec`):

| Key | Meaning |
|---|---|
| `title`, `paper` | Paper title and the path of its Markdown source |
| `links` | `paper` (page URL), `pdf`, `code`, `model`, `data`; `paper` and `code` must appear in every main post |
| `author_list`, `authors`, `summary`, `date` | Authors as `[{"name", "affiliations"}]` (preferred) or a free-text disclosure line, one-sentence summary, launch date. Copy gets names with affiliations; the arXiv Authors field gets plain names joined by `, `, taken from `author_list`, else `readme.authors`, else `authors` with bracketed affiliations, footnote digits and markers such as `*` stripped |
| `figures`, `hero_figure` | `[{"name", "png"}]`; copy refers to them as `[[fig:<name>]]` |
| `news_text`, `site_post`, `site_publication` | Optional site items: home news line, a ready post file (staged with a `links` front matter map unless it has one: `arxiv` from `arxiv_id`, else `pdf`, then `code`, `model`, `data`; `site_links` lists the keys to keep) and, from `bibtex` (the paper's own BibTeX entry), a `bibtex` front matter block so the post cites the paper, a publications entry (`file`, `entry`) |
| `repo_description`, `release_tag`, `citation`, `github` | Optional GitHub items; `github` overrides settings `/github` for this paper |
| `readme` | Optional README content (authors, affiliations, teaser, intro, four bullets, news, install, quickstart, predictors, measure, bibtex, license; `write: true` to replace the README) |
| `show_affiliations` | `false` keeps every institution out of all generated copy, README and model prompts: authors are plain names everywhere, not only on arXiv |
| `stale` | `patterns` (regexes for the superseded wording, or `{"re", "allow"}` with an allow list of its own), `allow` (regexes that make a match current, such as a scope word), `urls` (public pages the log does not hold, such as each post and README), `frozen` (URL to the reason it cannot change) |
| `blog_source`, `blog_strip`, `zh_question`, `zh_blog_figures`, `zhihu_article`, `juejin_draft` | Optional Chinese blog inputs: the English blog Markdown, extra line patterns to drop from it first (draft and status notes are always dropped), the question title, the figures to keep, an existing Zhihu article to update, and the editor URL (`https://juejin.cn/editor/drafts/<id>`) of an existing Juejin article to update |
| `arxiv_id`, `arxiv_primary_class` | The announced arXiv ID (README badges, CITATION.cff, llms.txt, geo and the after-arXiv steps use it) and, optionally, its primary category for BibTeX `primaryClass` (read from the arXiv API when unset) |
| `audit` | `commands` (`[{"cmd", "cwd"}]` that check numbers against the results data and exit non-zero on a mismatch), `counts` (noun phrase to the count every mention must state, such as `{"MoE models": 16}`), `outputs` (derived files whose numbers must all appear in the paper), `sources` (more files the audit covers, such as the paper's own source) |
| `arxiv` | `build` (commands that rebuild the report), `source_dir` (TeX folder to zip; the compiled PDF and build products stay out) or `package` (a ready zip), `pdf`, `fresh_after` (files the package must be newer than), `comments` (the new Comments field; unset keeps the old one), `abstract` (the new Abstract field) or `abstract_from_paper` (`true` takes it from the paper's Abstract heading or bold line, as plain text); with neither the old abstract stays |
| `site_publication.arxiv_lines`, `site_arxiv_files`, `awesome_lists` | Lines with `{id}`/`{url}` added under the publications entry's title line; more site files that must link arXiv; `[{"repo", "section"}]` lists to draft PRs for |
| `polish`, `fontcheck`, `typeset`, `release_check` | Pre-release checks on the paper itself; fields in [reference/quality-checks.md](reference/quality-checks.md) |
| `zh_blog_file`, `copy_files` | Owner-approved texts kept under `approved/` in the launch folder: the Chinese blog, and per platform a JSON object of copy fields or Markdown whose `# ` line is the title (X posts split by `---` lines). They are used verbatim and only checked |

## Steps

All commands are `python skills/paper-launch/scripts/paper_launch.py <command> <launch>`. Run the
model steps under `credvault exec` (or any secret injector) so the gateway key named by
`/rewriter/key_env` exists only in the process environment.

| Step | Command | What it does |
|---|---|---|
| 1 | `plan` | Takes each platform in `copy_files` verbatim and only checks it; writes copy for every other platform in `/platforms`, de-AIs every text field, keeps the original where a rewrite changes a number, formula, link or figure placeholder, checks platform rules, writes `launch-copy`, renders the banners and the review page |
| 2 | read the page | Fix any red card by editing `copy.json`, then `review` to recheck and rebuild the page. Once `blog.md` exists, the Zhihu and Juejin cards show and check that file, the text those platforms post; with an approved blog the Juejin summary also comes from it |
| 3 | `approve` (`--only x,linkedin` for some platforms) | Records a hash of each approved platform's copy; approving one platform keeps the others' approvals, and editing one platform's copy voids only that platform |
| 4 | `post` (`--dry-run` first) | Posts each approved platform through the author's logged-in Chrome at `/browser/cdp_url`, once; every attempt goes to `launch-log` |
| 5 | `site`, `github` (`--apply` to write) | Home news item, post and publications entry, then push; repository About, topics, a README in the short shape (checked, or generated from `readme`), CITATION.cff, llms.txt and a release, plus a README summary and FAQ draft |
| 5b | `zh-blog` | With `zh_blog_file` set, copies that approved blog verbatim and runs only the checks. Otherwise drops draft and status lines, translates the English blog in parallel chunks with the `/zh_blog/glossary` terms, checks each chunk (numbers, formulas, images, citations, dashes, half-width punctuation between Chinese characters), condenses it to a blog of about `/zh_blog/condense_ratio` with the listed figures and the key formulas, checks that no number is new, and writes `translation.md`, `blog.md` and a report; Zhihu and Juejin then post `blog.md` without its leading H1, under the title `/zh_blog/title_prefix` plus `zh_question` (or the platform copy's own title when `zh_question` is unset) |
| 6 | `geo` | Checks the Google Scholar `citation_*` tags, pings IndexNow, requests indexing and resubmits the sitemap in Search Console |
| 7 | `arxiv-id` (`--account`) | Finds the ID by title and author through the arXiv API, or among the articles the logged-in account owns on arxiv.org/user, with the month's submission quota; set it as `arxiv_id` |
| 8 | `after-arxiv [<id>]` (`--apply` to write) | Writes the arXiv ID into the code README badges and BibTeX, CITATION.cff, the Hugging Face cards and the site, checks the author's own texts, and drafts follow-ups that nothing sends; details in [reference/arxiv.md](reference/arxiv.md) |
| 11 | `stale` | After every new version and every update round: opens each public page of the launch in the logged-in browser (`links`, the arXiv and Hugging Face paper pages, every URL in `launch-log`, and `stale.urls`) and lists text matching `stale.patterns` that no `stale.allow` pattern excuses within the preceding paragraph; pages in `stale.frozen` (posts that cannot be edited, a banned subreddit, mirrored abstracts) are listed with the reason and do not fail; exits 1 on any other stale or unreadable page |
| 12 | `followup <file>` (`--apply`) | Runs an author-approved follow-up file from the launch folder, each action once (keyed in `launch-log`): `x-reply` under a post, `hf-paper-comment`, a new `linkedin` post, `github-social-preview` upload, and `edit` of an existing `hf-post`, `reddit` or `linkedin` post (LinkedIn finds it by a `match` text on the activity page) by exact `replace` pairs that must each occur once in the live text. Fix what `stale` lists by writing such a file |
| 9 | `audit` (`--accept-flagged`) | Runs the `audit.commands`, then checks Figure, Table, Section and Appendix references against what the paper defines, every declared count in the paper and outputs (digits and number words), and every number in the outputs against the paper, and fails when the arXiv Authors string (printed for a new submission) is not plain names; writes `audit.json` with a fingerprint of all audited files |
| 9b | `polish` (`--export`, `--reply`, `--apply`) | Protected paragraph polish through `llmcall` (or an outside model via `--export` and `--reply`): gated units, structure verified byte for byte, `polish_diff.md` for the author; `--apply` replaces the source |
| 9c | `fontcheck` | Printed size of every figure label, figure number and table in the built PDF against the floors; exits 1 on any violation |
| 9d | `release-check` (`--skip`, `--start`) | Runs `release_check.steps` in order (a `typeset` step checks page layout: abstract on page 1, widows, orphans, headings at a page foot, blank float pages, float distance, runts), stops at the first failing step that is not advisory, then prints the manual steps; its `audit` step writes the `audit.json` that `arxiv-replace` requires |
| 10 | `arxiv-replace` (`--apply`, `--agree`, `--submit`) | Refuses without a clean audit of the current files, rebuilds and zips the source; `--apply` walks arXiv's Replace steps to the preview, `--agree` ticks the certification and agreement boxes, `--submit` also submits; details in [reference/arxiv.md](reference/arxiv.md) |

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
  A title that already starts with `/zh_blog/title_prefix` does not get it twice.
- **Juejin:** images go through the editor's upload button; tags must exist in Juejin's catalog
  (unknown copy tags fall back to LLM, 人工智能, 深度学习), and publishing needs a bound phone number.
  `post --update` with `juejin_draft` set replaces that article's body, title and summary in place
  (category and tags kept) and clicks 更新 then 确定并更新; Juejin reviews the article again.
- **GitHub README:** one short shape (header with badges and authors, Introduction with four
  bullets, News, Installation, Quickstart, optional Trained Predictors and Measure a New Model,
  Citation, License, at most one table); detail tables go to a reproduction guide in the code repository's docs folder.
- **Hugging Face:** Articles need a paid plan; the adapter writes a Post of at most 2,000 characters and stops when the account is over its post quota.
- **arXiv:** replacement goes through the user page's Replace link (or the unfinished replacement's resume link) only; the walker clicks the named step buttons (Check Files, Accept and Continue, Confirm, Continue, and the Process page's Continue link) and ticks the certification and agreement boxes only with `--agree`. Each Replace start costs one of the month's submissions, so an unfinished one is always resumed. Comments must carry over what still holds from the old version (pages, figures, tables, links).
- **Xiaohongshu:** no adapter; the review page holds the copy and images to post by hand.

LinkedIn counts as posted only once the composer has closed.

An adapter that cannot tell whether a post went through logs `unclear` and stops for that platform;
check the platform before rerunning, since a duplicate public post is worse than a missing one.
