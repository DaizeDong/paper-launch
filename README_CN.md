# paper-launch

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

把一篇论文一次发到各个平台：先生成文案和配图，你看过一页总览点头后，再一条命令全部发出。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v0.6.0](https://img.shields.io/badge/Version-v0.6.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
<!-- /generated:badges -->

## 简介

paper-launch 读论文的 Markdown 源文件，为 X、Reddit、Hacker News、LinkedIn、知乎、掘金、Hugging Face 和小红书分别写好文案，用模型去掉 AI 腔，再用程序核对改写后的数字、公式和链接没有变。它会生成一张不带字的抽象头图，把所有平台的文案和图片排在一个本地网页里给你看。你确认之后，一条命令通过浏览器把帖子发出去，同时更新个人主页和代码仓库，并向搜索引擎提交收录。每次发版前，它只润色段落正文，不动结构和定稿的句子；量一遍图表在 PDF 里实际印出的字号；查一遍排版（摘要留在第一页，段落首行或末行不孤零零落在页底页顶，标题不落在页底，图表不离引用太远，最后一行不只剩一个词）；再按顺序把这篇论文自己的构建和检查全跑一遍。arXiv 公开之后，它把论文编号写进代码仓库、模型和数据集卡片以及主页，起草后续的外联文字；要更新 arXiv 版本，必须先通过一遍数字核对，作者栏也会改成只有人名。你已经认可的文本会原样使用，只做检查，不再重新生成。真实的发帖记录只存在你自己的私有伴生仓里。完整流程见 [SKILL.md](skills/paper-launch/SKILL.md)。

## 用法

```bash
S=skills/paper-launch/scripts/paper_launch.py
python $S plan    my-paper          # 生成各平台文案、去 AI 腔、核对数字和规则、出头图和总览页
python $S approve my-paper          # 看完总览页再确认
python $S post    my-paper --dry-run
python $S post    my-paper          # 通过你已登录的 Chrome 发帖，每个平台只发一次
python $S site    my-paper --apply  # 主页 News、文章、论文列表，然后推送
python $S github  my-paper --apply  # 仓库简介、话题、精简 README、CITATION.cff、llms.txt、Release
python $S geo     my-paper          # 检查 Scholar 标签，推送 IndexNow，在 Search Console 请求收录
python $S zh-blog my-paper          # 中文博客：分段翻译、逐段核对、压缩成知乎和掘金用的版本
python $S arxiv-id my-paper         # arXiv 公开后找到论文编号
python $S after-arxiv my-paper --apply  # 代码仓徽章、BibTeX、CITATION.cff，HF 卡片标签，主页链接；外联草稿
python $S audit   my-paper          # 数字对结果、交叉引用、计数、派生文件里的数字
python $S polish  my-paper          # 只润色段落正文：逐段把关，结构原样核对，给你一份改动对照
python $S fontcheck my-paper        # 量成品 PDF 里每张图的标签、数字和每张表实际印出来的字号
python $S release-check my-paper    # 按顺序跑这篇论文自己的构建和检查（含排版检查），最后列出要人工做的几步
python $S arxiv-replace my-paper --apply --agree  # 重建、打包、上传 arXiv 新版本，停在预览页
```

每次发布对应私有伴生仓里的一个 `launch.json`（见 [DATA.md](DATA.md)），字段说明和各平台的规矩写在 [SKILL.md](skills/paper-launch/SKILL.md)。

## 安装

<!-- generated:install -->
```text
/plugin install paper-launch --marketplace DaizeDong/paper-launch
```

```bash
npx skills add DaizeDong/paper-launch
```
<!-- /generated:install -->

想直接用源码的话，克隆仓库后打开隐私钩子：

```bash
git clone https://github.com/DaizeDong/paper-launch.git
cd paper-launch && git config core.hooksPath .githooks
```

## 文档

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [DATA.md](DATA.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
- [ROADMAP.md](ROADMAP.md)（英文）
- [docs/architecture.md](docs/architecture.md)（英文）
<!-- /generated:docs -->

## 配置

设置放在一个私有伴生仓里，[CONFIG.md](CONFIG.md) 列出了每个字段和初始化命令。运行需要 `jsonschema>=4.17`（见 `requirements.txt`）和 `fleet_guards` 包。

## 许可

MIT 许可，见 [LICENSE](LICENSE)。
