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
6. No new arXiv version leaves before a clean number audit of the current sources, and the browser walk stops before the final Submit unless `--submit` is given.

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
| `arxiv_id`, `arxiv_primary_class` | The announced arXiv ID (README badges, CITATION.cff, llms.txt, geo and the after-arXiv steps use it) and, optionally, its primary category for BibTeX `primaryClass` (read from the arXiv API when unset) |
| `audit` | `commands` (`[{"cmd", "cwd"}]` that check numbers against the results data and exit non-zero on a mismatch), `counts` (noun phrase to the count every mention must state, such as `{"MoE models": 16}`), `outputs` (derived files whose numbers must all appear in the paper), `sources` (more files the audit covers, such as the paper's own source) |
| `arxiv` | `build` (commands that rebuild the report), `source_dir` (TeX folder to zip; the compiled PDF and build products stay out) or `package` (a ready zip), `pdf`, `fresh_after` (files the package must be newer than), `comments` (the new Comments field; unset keeps the old one), `abstract` (the new Abstract field) or `abstract_from_paper` (`true` takes it from the paper's Abstract heading or bold line, as plain text); with neither the old abstract stays |
| `site_publication.arxiv_lines`, `site_arxiv_files`, `awesome_lists` | Lines with `{id}`/`{url}` added under the publications entry's title line; more site files that must link arXiv; `[{"repo", "section"}]` lists to draft PRs for |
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
| 7 | `arxiv-id` (`--account`) | Finds the ID by title and author through the arXiv API, or among the articles the logged-in account owns on arxiv.org/user, with the month's submission quota; set it as `arxiv_id` |
| 8 | `after-arxiv [<id>]` (`--apply` to write) | Puts the arXiv badge first on the code README's one-line flat badge row, gives each BibTeX entry the arXiv fields it lacks (`eprint`, `archivePrefix`, `primaryClass` from the arXiv API or `arxiv_primary_class`, and `journal` when no venue is named; a field counts only by its key, not by the ID inside a URL), adds the ID to CITATION.cff (DOI and identifiers), adds the `arxiv:<id>` tag, badge and the same BibTeX fields to the Hugging Face model and dataset cards (`HF_TOKEN` in the environment), appends the arXiv link to the site's news item and `arxiv_lines` to the publications entry, then pushes. The paper source, the site post and `site_arxiv_files` are the author's text: they are only checked and reported. Writes `after_arxiv.md` with drafts that nothing sends: HF Daily Papers submission and authorship claim, alphaXiv claim, arXiv's Link code & data, awesome-list PRs, X and Reddit follow-up replies |
| 9 | `audit` (`--accept-flagged`) | Runs the `audit.commands`, then checks Figure, Table, Section and Appendix references against what the paper defines, every declared count in the paper and outputs (digits and number words), and every number in the outputs against the paper; writes `audit.json` with a fingerprint of all audited files |
| 10 | `arxiv-replace` (`--apply`, `--agree`, `--submit`) | Refuses unless the audit is clean (or accepted) for the current files; runs `arxiv.build`, zips the source (leaving out empty TeX files nothing inputs) and reports empty TeX files still in use; without flags stops there. `--apply` resumes an unfinished replacement of the article listed under Article Submissions, or opens its Replace link, goes back to Add Files, deletes the old files, uploads the zip, sets the comments and abstract and walks the steps to the preview; there it downloads the compiled PDF (`arxiv_preview.pdf` in the work folder, page count printed), which is what makes arXiv show the final Submit button, and stops. `--agree` is the author's statement that ticks the Start page's contact certification and Submission Agreement; without it the walk stops on that page and names the boxes. `--submit` also clicks Submit and confirms the submission's status on the user page. An unknown page, or a button that does not advance the same page twice, stops the walk with its URL |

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
- **arXiv:** replacement goes through the user page's Replace link (or the unfinished replacement's resume link) only; the walker clicks the named step buttons (Check Files, Accept and Continue, Confirm, Continue, and the Process page's Continue link) and ticks the certification and agreement boxes only with `--agree`. Each Replace start costs one of the month's submissions, so an unfinished one is always resumed. Comments must carry over what still holds from the old version (pages, figures, tables, links).
- **Xiaohongshu:** no adapter; the review page holds the copy and images to post by hand.

LinkedIn counts as posted only once the composer has closed.

An adapter that cannot tell whether a post went through logs `unclear` and stops for that platform;
check the platform before rerunning, since a duplicate public post is worse than a missing one.
