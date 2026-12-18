# Architecture

One CLI, `skills/paper-launch/scripts/paper_launch.py`, drives seven modules:

| Module | Job |
|---|---|
| `copywriter.py` | Loads owner-approved texts verbatim, drops draft and status lines, translates and condenses the English blog into the Chinese blog with the same fidelity checks, and writes per-platform copy from the paper source through the configured rewriter, de-AIs each text field, and rejects any rewrite that adds a number, drops a link or changes a formula or figure placeholder. `rules_check` enforces platform rules (links in the first X post, a tag at the end of a Reddit title, title lengths) on the final copy. |
| `adapters.py` | Posts approved copy through the author's logged-in Chrome over the DevTools protocol, one function per platform, and holds the search-indexing calls (Scholar tag check, IndexNow, Search Console). |
| `followups.py` | After the launch: approved follow-up actions on posts that already exist (X reply, Hugging Face paper comment, LinkedIn post, GitHub social preview, exact-text edits of a Hugging Face Post, Reddit post or LinkedIn post) and the stale sweep that opens every public page and lists superseded wording. |
| `outlets.py` | The author's own outlets: the personal site (news item, post, publications entry, push) and the code repository (About, topics, a README in one short shape, CITATION.cff, llms.txt, release). Dry run unless `--apply`. |
| `arxiv_steps.py` | Everything after an arXiv ID: finding it (API or the account page), writing it into the code README, BibTeX, CITATION.cff, Hugging Face cards and site, the number audit (result checks, cross-references, declared counts, numbers in derived files), packaging and walking the arXiv replacement, and the outreach drafts. |
| `polish.py` | Protected paragraph polish: splits the paper losslessly into protected blocks and units, asks `llmcall` (or merges an outside reply), gates each unit for numbers, citations, math, cross-references, markup, terms, length, dashes and semicolons, and verifies the rebuilt structure against the source. |
| `checks.py` | Checks on the built paper: printed font sizes of figure and table text, the typeset check of page layout (abstract on page 1, widows, orphans, headings at a page foot, float pages and distance, runts), and the release-check runner that executes the steps `launch.json` lists (commands, LaTeX log, font check, typeset, layout assertions, audit, links, page renders) and prints the manual steps. |
| `paper_launch.py` | Commands, banner rendering (headless Chromium, text-free SVG), the review page, approval by content hash, and the append-only launch log. |

## Flow

```
launch.json + paper.md
      │ plan: generate → de-AI → fidelity check → rules check
      ▼
copy.json ──review──▶ review.html + banners (local)
      │ approve (hash of copy.json)
      ▼
post ──▶ X · Reddit · HN · HF · Juejin · Zhihu · LinkedIn   (log.jsonl, once per platform)
site / github (--apply) ──▶ personal site · code repository
geo ──▶ Scholar tags · IndexNow · Search Console
zh-blog ──▶ translation.md → blog.md (local) ──▶ Zhihu and Juejin posts
arxiv-id ──▶ after-arxiv ──▶ code README · CITATION.cff · HF cards · site (--apply); after_arxiv.md drafts
polish ──▶ polished.md + polish_diff.md (local) ──--apply──▶ paper source
release-check ──▶ format · build · LaTeX log · fontcheck · typeset · layout · audit · links · detector · page renders ──▶ manual steps
audit ──▶ audit.json ──gate──▶ arxiv-replace ──▶ build · zip · Replace or resume walk (stops at the preview)
```

## Boundaries

- The browser is the author's: adapters never log in, solve a challenge or retry an unclear post.
- The rewriter is configuration: `llmcall` with its installed policy, or an OpenAI-compatible
  gateway with an ordered model list whose key exists only in the process environment.
- UI selectors follow the platforms' current pages and the author's interface language (LinkedIn
  and Zhihu labels are matched in Chinese and English where they differ); a changed page fails the
  adapter with a message instead of posting something partial.
