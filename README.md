# paper-launch

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

Launch a research paper on every platform from one reviewed page.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v0.8.0](https://img.shields.io/badge/Version-v0.8.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
<!-- /generated:badges -->

## What It Is

paper-launch reads a paper's Markdown source and writes copy for X, Reddit, Hacker News, LinkedIn, Zhihu, Juejin, Hugging Face and Xiaohongshu, removes the AI tone with a model and checks in code that every number, formula and link survived. It renders a text-free abstract banner and lays every platform's copy and images out on one local review page. After you approve, one command posts through your own logged-in browser, updates your site and code repository, and asks search engines to index the paper page. Before each release it polishes paragraphs without touching structure or frozen text, measures the printed font size of figures and tables, checks the typeset pages (abstract on page 1, widows, orphans, headings at a page foot, float placement, one-word last lines), and runs the paper's own build and checks in one ordered release check. Once arXiv announces the paper, it writes the ID into the code repository, model and dataset cards and site, drafts the follow-ups, sweeps every public page for wording a new version superseded, runs the approved follow-ups (replies, comments and edits of existing posts), and uploads a new version only after a clean number audit, with the arXiv Authors field set to plain names. Texts you have already approved are used verbatim and only checked. Real launch records live only in your private companion repository. The full procedure is in [SKILL.md](skills/paper-launch/SKILL.md).

## Use

```bash
S=skills/paper-launch/scripts/paper_launch.py
python $S plan    my-paper          # copy for every platform, de-AI, fidelity and rule checks, banners, review page
python $S approve my-paper          # after reading the review page
python $S post    my-paper --dry-run
python $S post    my-paper          # posts once per platform through your logged-in Chrome
python $S site    my-paper --apply  # home news item, post, publications entry, push
python $S github  my-paper --apply  # repository About, topics, short README, CITATION.cff, llms.txt, release
python $S geo     my-paper          # Scholar tags, IndexNow, Search Console
python $S zh-blog my-paper          # Chinese blog for Zhihu and Juejin: translate, check, condense
python $S arxiv-id my-paper         # find the arXiv ID once it is announced
python $S after-arxiv my-paper --apply  # arXiv badge, BibTeX, CITATION.cff, HF card tags, site links; outreach drafts
python $S audit   my-paper          # numbers against results, cross-references, counts, numbers in derived files
python $S polish  my-paper          # protected paragraph polish: gated units, structure verified, a diff to read
python $S fontcheck my-paper        # printed size of every figure label, figure number and table in the built PDF
python $S release-check my-paper    # the paper's own build and checks in order (a typeset step among them), then the manual steps
python $S arxiv-replace my-paper --apply --agree  # rebuild, zip, upload a new arXiv version; stops at the preview
```

Each launch is a `launch.json` in the private companion ([DATA.md](DATA.md)); its fields and the
platform rules the adapters follow are in [SKILL.md](skills/paper-launch/SKILL.md).

## Install

<!-- generated:install -->
```text
/plugin install paper-launch --marketplace DaizeDong/paper-launch
```

```bash
npx skills add DaizeDong/paper-launch
```
<!-- /generated:install -->

Or clone it and enable the privacy hooks:

```bash
git clone https://github.com/DaizeDong/paper-launch.git
cd paper-launch && git config core.hooksPath .githooks
```

## Documentation

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [DATA.md](DATA.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
- [ROADMAP.md](ROADMAP.md)
- [docs/architecture.md](docs/architecture.md)
<!-- /generated:docs -->

## Configuration

Settings live in a private companion repository; [CONFIG.md](CONFIG.md) lists every field and the setup commands. It needs `jsonschema>=4.17` (`requirements.txt`) and the `fleet_guards` package.

## License

MIT, see [LICENSE](LICENSE).
