# Configuration

Everything paper-launch reads from its private companion. The schema is [config.schema.json](config.schema.json); the blocks below are generated from it, the companion layout and the migrations, and the prose around them covers workflows.

To upgrade a companion after a release, run `python skills/paper-launch/scripts/config_cli.py migrate`, read the plan, then rerun it with `--apply` and commit in the companion.

## First Setup

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `PAPER_LAUNCH_CONFIG`, then a proven sibling `paper-launch-config`; `PAPER_LAUNCH_DATA_DIR` is retired and refused.

```bash
python skills/paper-launch/scripts/config_cli.py init --config-dir <private-clone>
python skills/paper-launch/scripts/config_cli.py set settings /author/name <value>
python skills/paper-launch/scripts/config_cli.py set settings /browser/cdp_url <value>
python skills/paper-launch/scripts/config_cli.py set settings /rewriter/kind <value>
python skills/paper-launch/scripts/config_cli.py doctor
```

Optional groups:

- `settings /site` is off while absent; turn it on with `set settings /site/base_url <value>`.
- `settings /github` is off while absent; turn it on with `set settings /github/repo <value>`.
- `settings /zh_blog` is off while absent; turn it on with `set` on any of its fields.
<!-- /generated:config-setup -->

## Documents

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `settings` | `config/settings.json` | single | always active |
<!-- /generated:config-documents -->

## Fields

<!-- generated:config-fields -->
### `settings`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/author` | group | always active | | | Who the copy speaks for. |
| `/author/name` | string | required | per-user |  | Author name used in disclosure lines. |
| `/author/handles` | object | `{}` | per-user |  | Account handle per platform, used to check the logged-in account before posting. |
| `/platforms` | array of string | `["x", "reddit", "hn", "linkedin", "zhihu", "juejin", "hf", "xiaohongshu"]` | per-user |  | Platforms to generate copy for and, where an adapter exists, to post to. |
| `/reddit_subreddit` | string | `"MachineLearning"` | per-user |  | Subreddit for the research post. |
| `/browser` | group | always active | | | The logged-in Chrome the adapters drive. |
| `/browser/cdp_url` | string | required | per-machine |  | DevTools endpoint of a Chrome where the author is logged in to every platform. |
| `/rewriter` | group | always active | | | Which model writes and de-AIs the copy. |
| `/rewriter/kind` | string: `"llmcall"`, `"openai-compatible"` | required | per-user |  | llmcall uses the installed llmcall policy; openai-compatible calls the gateway below. |
| `/rewriter/base_url` | string or null | `null` | per-user |  | Chat-completions base URL of an OpenAI-compatible gateway. |
| `/rewriter/models` | array of string | `[]` | per-user |  | Models to try in order; the next is used when one is rate limited or unavailable. |
| `/rewriter/key_env` | string | `"PAPER_LAUNCH_GATEWAY_KEY"` | per-user |  | Environment variable that holds the gateway key at run time. |
| `/site` | group | off while absent | | | The author's site that hosts the paper page, for search indexing. |
| `/site/base_url` | string | required | per-user |  | Site root URL. |
| `/site/indexnow_key` | string or null | `null` | per-user |  | IndexNow key whose key file is served at the site root; null skips IndexNow. |
| `/site/search_console` | boolean | `false` | per-user |  | Request indexing and resubmit the sitemap in Google Search Console through the browser. |
| `/site/repo_path` | string or null | `null` | per-machine |  | Local git clone of the site; the site step writes the news item and post there and pushes it. Path: external. |
| `/site/news_file` | string | `"_data/news.yml"` | per-user |  | YAML list of home-page news items, newest first, each with date and text. |
| `/site/posts_dir` | string | `"_posts"` | per-user |  | Folder of dated Markdown posts in the site clone. |
| `/site/images_dir` | string | `"images"` | per-user |  | Folder in the site clone that receives the post's figures, one subfolder per launch. |
| `/github` | group | off while absent | | | The paper's public code repository on GitHub. |
| `/github/repo` | string | required | per-user |  | owner/name of the code repository. |
| `/github/clone_path` | string or null | `null` | per-machine |  | Local clone the github step edits; null limits the step to repository settings. Path: external. |
| `/github/gh_account` | string or null | `null` | per-user |  | gh account to switch to for this repository; the previous active account is restored afterwards. |
| `/github/topics` | array of string | `[]` | per-user |  | Repository topics to add; they are search keywords on GitHub. |
| `/zh_blog` | group | off while absent | | | Chinese blog built from the English blog for Zhihu and Juejin. |
| `/zh_blog/glossary` | object | `{}` | per-user |  | Fixed English-to-Chinese term pairs the translation must use. |
| `/zh_blog/title_prefix` | string | `"\u3010\u7814\u7a76\u5206\u4eab\u3011"` | per-user |  | Prefix of the Chinese title, followed by the launch's zh_question or, without one, the platform copy's own title. |
| `/zh_blog/chunk_chars` | integer | `9000` | shared |  | Largest chunk sent for translation; chunks split at level-2 headings. |
| `/zh_blog/condense_ratio` | number | `0.4` | shared |  | Target length of the condensed blog relative to the translation. |
| `/zh_blog/key_formulas` | integer | `3` | shared |  | How many display formulas the condensed blog keeps. |

- `/author/name`: Synthetic example: `"Alex Doe"`.
- `/author/handles`: Synthetic example: `{"x": "alexdoe_ai"}`.
- `/browser/cdp_url`: Synthetic example: `"http://127.0.0.1:9222"`.
- `/rewriter/kind`: Synthetic example: `"openai-compatible"`.
- `/rewriter/base_url`: Synthetic example: `"https://gateway.example.com/v1"`.
- `/rewriter/models`: Synthetic example: `["model-a", "model-b"]`.
- `/site/base_url`: Synthetic example: `"https://alexdoe.example.com"`.
- `/site/repo_path`: Synthetic example: `"~/sites/alexdoe.example.com"`.
- `/github/repo`: Synthetic example: `"alexdoe/example-paper-code"`.
- `/github/clone_path`: Synthetic example: `"~/code/example-paper-code"`.
- `/github/gh_account`: Synthetic example: `"alexdoe"`.
- `/github/topics`: Synthetic example: `["mixture-of-experts", "llm-inference"]`.
- `/zh_blog/glossary`: Synthetic example: `{"ceiling": "上限", "fork": "分叉"}`.
<!-- /generated:config-fields -->

## Assets

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

## Secrets

<!-- generated:config-secrets -->
No secrets are declared.
<!-- /generated:config-secrets -->

## Environment

<!-- generated:config-env -->
No runtime variables beyond the field overrides above.
<!-- /generated:config-env -->

## Versions

<!-- generated:config-versions -->
- Schema 1 (identity): Adopt config.schema.json.
- Schema 2 (identity): Add optional zh_blog group.
<!-- /generated:config-versions -->
