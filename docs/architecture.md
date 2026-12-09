# Architecture

One CLI, `skills/paper-launch/scripts/paper_launch.py`, drives four modules:

| Module | Job |
|---|---|
| `copywriter.py` | Loads owner-approved texts verbatim, drops draft and status lines, translates and condenses the English blog into the Chinese blog with the same fidelity checks, and writes per-platform copy from the paper source through the configured rewriter, de-AIs each text field, and rejects any rewrite that adds a number, drops a link or changes a formula or figure placeholder. `rules_check` enforces platform rules (links in the first X post, a tag at the end of a Reddit title, title lengths) on the final copy. |
| `adapters.py` | Posts approved copy through the author's logged-in Chrome over the DevTools protocol, one function per platform, and holds the search-indexing calls (Scholar tag check, IndexNow, Search Console) and the after-arXiv drafts. |
| `outlets.py` | The author's own outlets: the personal site (news item, post, publications entry, push) and the code repository (About, topics, a README in one short shape, CITATION.cff, llms.txt, release). Dry run unless `--apply`. |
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
after-arxiv ──▶ drafts for HF Daily Papers and list PRs
```

## Boundaries

- The browser is the author's: adapters never log in, solve a challenge or retry an unclear post.
- The rewriter is configuration: `llmcall` with its installed policy, or an OpenAI-compatible
  gateway with an ordered model list whose key exists only in the process environment.
- UI selectors follow the platforms' current pages and the author's interface language (LinkedIn
  and Zhihu labels are matched in Chinese and English where they differ); a changed page fails the
  adapter with a message instead of posting something partial.
