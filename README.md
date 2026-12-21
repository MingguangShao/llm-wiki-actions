# LLM Wiki Actions

一份用 **Obsidian + GitHub Actions** 自动维护 Markdown 知识库的项目模板。

- 在 Obsidian 里写笔记。原始资料放进 `raw/`，整理好的内容直接写入 `wiki/`。
- Runner 每小时用 Git 找增量和相关页面，Writer 提出修改，Reviewer 复核。低风险新增、索引、关联和补充可选自动合并，原文改写走草稿 PR，冲突提 Issue。另有每周查重和每月时效检查。
- 进度保存在独立分支 `knowledge-processed`。GitHub Pages 按天统计新增、模型请求和合并结果。

点 **Use this template → Create a new repository**，只复制默认分支，建议选 Private。默认预览，模型和自动合并均关闭。

[配置教程](docs/guide.md) · [工作流](.github/workflows/wiki.yml) · [示例看板（模拟数据）](https://mingguangshao.github.io/llm-wiki-actions/demo.html)

## 系列文章

1. [用 Obsidian 打造 LLM-Wiki 经验分享](https://zhuanlan.zhihu.com/p/2026793291014842204)
2. [LLM-Wiki 接入实践分享](https://zhuanlan.zhihu.com/p/2118402054146336283)
3. [LLM-Wiki 自动维护实践（完结篇）](docs/guide.md)
