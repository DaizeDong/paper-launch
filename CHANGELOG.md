# Changelog

## [Unreleased]

- `site` gives a staged post a `links` front matter map from `launch.json` when the post has none: `arxiv` (or `pdf` when there is no arXiv ID, so the layout shows one Paper button), `code`, `model` and `data`, narrowed by the new field `site_links`.
- New `launch.json` field `bibtex`, the paper's own entry; `site` writes it into a staged post's front matter so the post cites the paper, not the web page.

## [0.9.0] - 2026-12-18

- `followup` edits an existing LinkedIn post: it finds the post by a `match` text on the activity page and replaces exact text in the editor.
- New `launch.json` field `show_affiliations`: `false` makes every generated copy, README and model prompt name authors only, never institutions.
- arXiv steps log in by themselves from `ARXIV_USERNAME` and `ARXIV_PASSWORD` when the browser is logged out.
- `arxiv-replace` clicks Continue on the Start page (jumping to Add Files dropped the ticked boxes and looped), scrolls the Submission Agreement so its Accept button enables, and leaves images no `.tex` references (page renders, unused figures) out of the package, which arXiv's Check Files rejected.
- `stale` opens each page in a fresh tab, reads PDFs directly, and takes per-pattern allow lists.
- Zhihu updates count images already hosted in the body and confirm an update on the live article, since the editor no longer leaves its URL.
- Config schema unchanged; no migration.

## [0.8.0] - 2026-12-17

- New `stale`: opens every public page of a launch in the logged-in browser and lists wording a new version superseded, with `launch.json` `stale` (`patterns`, `allow`, `urls`, `frozen`). Frozen pages (uneditable posts, a banned subreddit, mirrored abstracts) are reported with their reason and do not fail.
- New `followup <file>`: runs an approved list of actions on posts that already exist, each once: a reply under an X post, a comment on the Hugging Face paper page, a new LinkedIn post, the GitHub social preview upload, and exact-text edits of a Hugging Face Post or a Reddit post (a subreddit ban is reported, not retried).
- `geo` reaches the Search Console search box in a headless window and reports Google's own error dialog instead of `unknown`.
- GitHub release notes lead with the arXiv link.
- Config schema unchanged; no migration.

## [0.7.0] - 2026-12-17

- `approve --only x,linkedin` approves some platforms; the approval now holds one hash per platform, so a later approval keeps the earlier ones and editing one platform's copy voids only that platform. An approval written by an older version must be redone.
- `post --update` also updates an existing Juejin article in place when `launch.json` names its editor URL in the new field `juejin_draft`, instead of publishing a duplicate.
- Zhihu and Juejin titles that already carry `/zh_blog/title_prefix` no longer get it twice.
- `post` also counts an `updated` log entry as an existing article, so a plain `post` no longer publishes a duplicate of an article that was only ever updated.

## [0.6.0] - 2026-12-16

- The arXiv Authors field is now plain names joined by `, `, never affiliations, footnote numbers or markers. It comes from the new structured `launch.json` field `author_list` (`[{"name", "affiliations"}]`), else `readme.authors`, else the free-text `authors` line with bracketed affiliations, LaTeX, digits and symbols such as `*` and the dagger stripped. Copy still gets names with affiliations, built from `author_list` when `authors` is absent.
- `arxiv-replace --apply` sets the Authors field on the Metadata step, next to comments and abstract, so a replacement also repairs an old field; the dry run prints it and refuses when it would not be plain names.
- `audit` prints the arXiv Authors string to use for a new submission and fails when it is not plain names.
- `arxiv-id` and `after-arxiv` read the live abs page and report when its author line holds brackets, digits or markers.
- Config schema unchanged; no migration.

## [0.5.0] - 2026-12-12

- New `typeset` step kind in `release-check`: reads the built PDF and fails on the abstract running past page 1, a paragraph's first line alone at a page foot, its last one or two lines alone at a page top, a heading in the bottom band of a page with no text after it, a float-only page that is mostly blank, a figure or table printed more than one page after its first citation (Introduction citations exempt), and a one-word last line in the abstract or a caption. Body-paragraph runts are notes.
- New `launch.json` field `typeset` (top level, merged with a step's own `typeset`): `pdf` plus configurable thresholds (`widow_lines`, `heading_foot_frac`, `floatpage_blank_max`, `float_distance_max`, `runt_fail`, `warn` and others); config schema unchanged.

## [0.4.0] - 2026-12-11

- New `polish`: protected paragraph polish. Only one-paragraph units without their lead-ins go to the model (installed `llmcall`, or any outside model through `--export` and `--reply`); headings, math, tables, HTML blocks, footnotes, frozen paragraphs and their lists never leave the process. Each unit passes a fidelity gate (numbers, citations, inline math, cross-references, markup, terms, length, no dashes or new semicolons) or keeps its original; the rebuilt document must match the source's structure byte for byte. Writes `polished.md`, `polish_report.json` and `polish_diff.md`; `--apply` replaces the source.
- New `fontcheck`: measures the printed glyph size of every figure label, figure number and table in the built PDF against configurable floors (defaults 7.5, 8 and 8 pt).
- New `release-check`: runs the ordered steps in `launch.json` `release_check` (commands, LaTeX log, font check, layout assertions, audit, links, page renders; advisory steps only report), then prints the manual steps. Its audit step writes the `audit.json` that `arxiv-replace` requires.
- New `launch.json` fields `polish`, `fontcheck` and `release_check`; config schema unchanged. Needs `pymupdf` for the PDF checks.
- The `llmcall` rewriter now reads llmcall's result correctly; it used to report no text for every answer.

## [0.3.3] - 2026-12-11

- `after-arxiv` gives each BibTeX entry, in the code README and the Hugging Face cards, the arXiv fields it lacks: `eprint`, `archivePrefix`, `primaryClass` (read from the arXiv API, or `arxiv_primary_class` in the launch) and `journal` when no venue is named. A field is judged by its key; an entry whose only trace of the ID was its URL used to be left without `eprint`. Keys padded to one column stay aligned.

## [0.3.2] - 2026-12-10

- `arxiv-replace` can set the new version's Abstract field: `arxiv.abstract` gives the text, or `arxiv.abstract_from_paper: true` takes it from the paper's Abstract heading or bold line as plain text. With neither, the old abstract stays, as before. The walk used to keep the old abstract even when the paper's abstract had changed.

## [0.3.1] - 2026-12-10

- `arxiv-replace` resumes an unfinished replacement listed under Article Submissions instead of starting a second one (each start costs a monthly submission), and goes back to Add Files so the new package replaces what is there.
- New `--agree`: the author's statement that ticks the Start page's contact certification and the Submission Agreement (accepted in its modal); without it the walk stops on that page and names the boxes instead of clicking Continue until it gives up.
- The Process page's Continue link is followed; a button that fails to advance the same page twice stops the walk with the page's error text.
- At the preview the walk downloads the compiled PDF to `arxiv_preview.pdf` and prints its page count; arXiv shows the final button (now labelled Submit) only after that view.
- `--submit` confirms the submission's status on the user page; the old text check matched the preview page's own "Unsubmitted" wording.
- The source zip leaves out empty TeX files that nothing inputs.

## [0.3.0] - 2026-12-09

- `arxiv-id`: finds the arXiv ID by title and author through the arXiv API, or with `--account` among the articles the logged-in account owns on arxiv.org/user, with the month's submission quota.
- `after-arxiv` (`--apply` to write): puts the arXiv badge first on the code README's one-line flat badge row, adds the ID to its BibTeX and CITATION.cff, adds the `arxiv:<id>` tag, badge and BibTeX ID to the Hugging Face model and dataset cards, appends the arXiv link to the site news item and `site_publication.arxiv_lines` to the publications entry, and checks the paper source, site post and `site_arxiv_files`. Drafts for HF Daily Papers, alphaXiv, arXiv's Link code & data, awesome-list PRs and X and Reddit replies go to `after_arxiv.md`; nothing is sent.
- `audit`: runs the launch's result checks, then checks Figure, Table, Section and Appendix references, declared counts (digits and number words) and numbers in derived files against the paper, and fingerprints every audited file.
- `arxiv-replace`: refuses without a clean audit of the current files, rebuilds, zips the TeX source without build products and flags empty TeX files; `--apply` walks arXiv's Replace steps and stops before Submit Article, `--submit` also submits.
- README header badges are flat and on one line with arXiv first; CITATION.cff and llms.txt carry the arXiv ID; the geo Scholar check also asks for `citation_arxiv_id` once the ID is set.
- New `launch.json` fields: `arxiv_id`, `audit`, `arxiv`, `site_publication.arxiv_lines`, `site_arxiv_files`, `awesome_lists`. Config schema unchanged.

## [0.2.3] - 2026-12-09

- Review page: once `blog.md` exists, the Zhihu and Juejin cards show and check that file, the text those platforms actually post, instead of the older generated copy; with an approved blog the Juejin summary also comes from it.

## [0.2.2] - 2026-12-09

- Owner-approved texts are used verbatim and only checked: `launch.json` fields `zh_blog_file` (the Chinese blog) and `copy_files` (per-platform copy, JSON or Markdown) skip generation in `zh-blog` and `plan`, and the review page marks them approved, verbatim. They live in the launch's new `approved/` folder in the companion.
- Draft and status lines (English or Chinese) are always dropped from the source before translating and from the condensed blog.

## [0.2.1] - 2026-12-09

- X: every selector is scoped to the compose dialog (the Home composer behind it reuses the same ids), a reply image attaches to its own post, and a missing dialog stops with "not logged in".
- Reddit: a missing submit form stops with "not logged in" instead of a timeout logged as unclear.
- Hacker News: the username comes from the logged-in session, the story is matched by its URL, and a duplicate or rejected submission stops before the first comment; comment selectors are scoped to the comment form.
- Hugging Face: stops on the post quota banner or a disabled Post button, checks the 2,000-character limit, waits for the image upload, and waits for the real post URL.
- Juejin: tags come from Juejin's catalog (unknown copy tags fall back to LLM, 人工智能, 深度学习), an unmatched search is cleared without dropping a picked tag, and a disabled publish button stops the run. The copywriter asks for catalog tags.
- Zhihu: the editor is cleared through a DOM range and proven free of text and images, a second import opens the menu reliably, every figure must have a zhimg URL, the Markdown import is polled instead of a fixed wait, and the publish button is matched exactly.
- LinkedIn: only visible buttons in the open composer count, a disabled button stops the run, and the post counts only once the composer has closed.
- Zhihu and Juejin blog posts drop `blog.md`'s leading H1, and without `zh_question` use the platform copy's own title after the prefix.
- Config schema stays at version 2; only the `/zh_blog/title_prefix` description changed, no migration needed.

## [0.2.0] - 2026-12-09

- `zh-blog`: translates the English blog in parallel chunks with a configurable glossary, checks every chunk (numbers, formulas, images, citations, dashes, half-width punctuation between Chinese characters), condenses it to a short Chinese blog, and checks that no number is new. Zhihu and Juejin post the result under `/zh_blog/title_prefix` plus the question title.
- Zhihu: the editor is proven empty before each import, the image count and first heading are checked before publishing, and `post --update` updates an existing article in place.
- GitHub step: generates and checks a README in one short shape (header, Introduction, News, Installation, Quickstart, optional Trained Predictors and Measure a New Model, Citation, License); detail tables belong in `docs/REPRODUCE.md`.
- Config schema 2: optional `zh_blog` group (glossary, title prefix, chunk size, condense ratio, key formulas). Run `config_cli.py migrate --apply`.

## [0.1.0] - 2026-12-09

- Initial release: plan, review, approve and post a paper launch on X, Reddit, HN, LinkedIn, Zhihu, Juejin and Hugging Face; site and GitHub updates; search indexing.
