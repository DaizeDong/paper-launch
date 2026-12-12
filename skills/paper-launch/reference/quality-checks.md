# Quality Checks Before a Release

Three commands check the paper itself, and the release check's `typeset` step checks its pages before it is released or replaced on arXiv. They read their
settings from the launch's `launch.json`.

## Fields

| Key | Meaning |
|---|---|
| `polish` | `source` (default `paper`), `glossary` (JSON of term to variants), `frozen` (paragraphs kept verbatim with the list right after them), `protect_div_classes` (HTML blocks kept whole, default `["abstract"]`), `stop_headings` (default `["References"]`), `protected_terms`, `names_from_table` (a caption such as `Table 1` whose first column holds names), `ratio` (default `[0.7, 1.3]`), `batch`, `workers`, `instructions` (extra style rules for the model) |
| `fontcheck` | `pdf` (built PDF), `body_tex` (the TeX body, so every included figure must have measured text), floors `figure_label_min` (default 7.5), `figure_number_min` (8), `table_min` (8) in printed points, `body_fonts` (font name prefixes that are body text, default Latin Modern and Computer Modern) |
| `typeset` | `pdf` (built PDF); `abstract_heading` (default `Abstract`, `null` skips the abstract check), `end_heading` (default `References`; a float after it counts only citations after it), `plain_headings` (unnumbered headings, default `References`, `Appendix`), `widow_lines` (default 2), `heading_foot_frac` (bottom band of the text area, default 0.15), `floatpage_blank_max` (default 0.40), `float_distance_max` (pages, default 1), `exempt_intro` (Introduction citations do not count, default `true`), `runt_fail` (where a one-word last line fails: `abstract`, `caption`, `body`; default the first two), `warn` (kinds reported as notes), `body_fonts`, `caption_pattern`, `page_number_zone` |
| `release_check` | `steps` run in order, each with `name`, `kind` and `advisory` (an advisory step reports and never stops the run): `cmd` (`cmd` or `cmds` with `cwd`, `env`, `reachable` URL that must answer first, `show` lines of output), `latex_log` (`log`, `overfull_max_pt`), `fontcheck`, `typeset` (fields as above, merged over the top-level `typeset`), `layout` (`files` by label, PDFs read as text, and `assert` items with `contains` or `absent`), `audit`, `links` (`file`), `render` (`pdf`, `out`, `dpi`); `path_prepend` for every command; `manual` steps printed as A, B, C after the automatic ones pass |

## Commands

| Step | Command | What it does |
|---|---|---|
| 9b | `polish` (`--export`, `--reply`, `--apply`) | Splits the paper into units, sends them in batches through the installed `llmcall` policy (or `--export` writes them for any outside model and `--reply` merges its answer), gates each unit, rebuilds the document and checks that every protected block is byte-identical and the units line up one to one. Writes `polished.md`, `polish_report.json` and `polish_diff.md` in the work folder; `--apply` replaces the source |
| 9c | `fontcheck` | Measures the glyph sizes that print in the built PDF: every figure label and number against its floor, every figure the TeX body includes must have measured text, every table against `table_min`; exits 1 on any violation |
| 9d | `release-check` (`--skip`, `--start`) | Runs `release_check.steps` in order (typically the paper's format check, every build, the LaTeX log, `fontcheck`, `typeset`, layout assertions per output, `audit`, links, an advisory AI-style detector, a render of every page), stops at the first failing step that is not advisory, logs the result and prints the `manual` steps. The `audit` step writes the same `audit.json` that `arxiv-replace` requires |

## Typical Order

1. Edit the paper source. For sentence-level polish, run `polish`, read `polish_diff.md`, then `polish --apply`. Whole-section rewrites are not part of this tool.
2. Run `release-check`. A typical step list: the paper's own format check, every build (web page, LaTeX copy, report PDF, SEO head, site post), `latex_log`, `fontcheck`, `typeset`, `layout` assertions per output (for example, a findings list present and no summary box), `audit`, `links`, an advisory AI-style detector as a `cmd` step with `reachable` set to its gateway, and `render`.
   A `typeset` failure is fixed cheapest first without changing meaning: LaTeX controls (widow and club penalties, a needspace before headings, float placement, title-block spacing), then figure height, and only then a minimal wording trim the author approves.
3. Walk the printed manual steps (look at every page image, cold-read, read the detector report, walk the paper's spec, show the author every change to the author's text, commit and sync).
4. Only then `arxiv-replace`, which requires the clean `audit.json` that the release check's `audit` step wrote.
