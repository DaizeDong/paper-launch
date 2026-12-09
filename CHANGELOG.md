# Changelog

## [0.2.0] - 2026-12-09

- `zh-blog`: translates the English blog in parallel chunks with a configurable glossary, checks every chunk (numbers, formulas, images, citations, dashes, half-width punctuation between Chinese characters), condenses it to a short Chinese blog, and checks that no number is new. Zhihu and Juejin post the result under `/zh_blog/title_prefix` plus the question title.
- Zhihu: the editor is proven empty before each import, the image count and first heading are checked before publishing, and `post --update` updates an existing article in place.
- GitHub step: generates and checks a README in one short shape (header, Introduction, News, Installation, Quickstart, optional Trained Predictors and Measure a New Model, Citation, License); detail tables belong in `docs/REPRODUCE.md`.
- Config schema 2: optional `zh_blog` group (glossary, title prefix, chunk size, condense ratio, key formulas). Run `config_cli.py migrate --apply`.

## [0.1.0] - 2026-12-09

- Initial release: plan, review, approve and post a paper launch on X, Reddit, HN, LinkedIn, Zhihu, Juejin and Hugging Face; site and GitHub updates; search indexing.
