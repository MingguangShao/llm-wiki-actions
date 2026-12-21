# LLM Wiki Actions

用 Obsidian 写笔记，用 GitHub Actions 定时整理。Python 标准库 + Git，无需本地常驻 Agent。默认预览，模型调用和自动合并都关闭。

[完整实践与流程图](docs/guide.md) · [模拟合并示例](https://mingguangshao.github.io/llm-wiki-actions/demo.html) · [参考仓库实时看板](https://mingguangshao.github.io/llm-wiki-actions/) · [参考仓库运行记录](https://github.com/MingguangShao/llm-wiki-actions/actions)

## 先跑一次

1. 点 **Use this template → Create a new repository**，仅复制默认分支，建议使用私有仓库，默认分支保持 main。不要把个人笔记提交到公开示例仓库。
2. 在自己的 raw/ 下提交一份虚构的借阅规则 Markdown。在 Actions → Wiki → Run workflow 选择 ingest，保留 preview。查看 Summary 的候选文件，模型请求应为 0。首次正式运行会读取所有 raw/ 文件，接入旧库前先评估规模。
3. 将仓库克隆到本地，在 Obsidian 中作为库打开。安装 Obsidian Git，开启启动时拉取、推送前拉取，自动拉取设 5 分钟，自动提交并推送设 10 分钟，合并策略用 merge。发生冲突先人工处理。插件和本地配置不会提交。
4. 确认模型服务可处理这些资料后，按下表配置。Settings → Actions → General 允许 GitHub Actions 创建 PR，开启 Issues。工作流使用内置 GITHUB_TOKEN 写分支、提 PR 和 Issue。仅信任能改 main 和工作流的人，保护默认分支并限制 Secrets。机器人不提交 GitHub 审批意见。
5. 设置 WIKI_LIVE 为 1 后定时任务即生效。也可手动取消 preview 运行。查看 Pull requests、Issues 和分支 knowledge-processed 的 README。**不要合并或复制进度分支**。设回 0 可停止调用模型，禁用 workflow 可停止调度。

## Settings → Secrets and variables → Actions

|类型|名称|用途|
|---|---|---|
|Secret|LLM_API_KEY|获准的模型服务密钥，仅正式运行需要|
|Variable|LLM_API_URL|完整 HTTPS Chat Completions 地址，Bearer 认证，返回纯 JSON 文本，禁止重定向|
|Variable|LLM_MODEL|Writer 模型 ID|
|Variable|REVIEW_MODEL|可选，默认同模型另起请求|
|Variable|WIKI_LIVE|1 启用模型，默认预览|
|Variable|AUTO_LINK|1 允许尝试合并单条关联链接，默认所有提案均为草稿|
|Variable|WIKI_PAGES|1 发布网页，先在 Settings → Pages 将 Source 设为 GitHub Actions|

Pages 可能公开文件名、路径、PR 标题及运行时间。私有库建议仅看进度分支。启用 Pages 后手动运行 dashboard 即可刷新。站点仅展示最近 100 条新增、60 轮任务、150 条处理结果和机器人 PR 列表，卡片统计全部历史。分支 progress.json 保留正式结果。预览不会消费增量。main 推送仅测试和刷新看板。

![维护流程](docs/flow.png)

## 调度与边界

- 上海时间每小时第 17 分检查 raw/，周日 03:31 逐页轮换片段查重和补链接，每月 1 日 04:41 检查动态表述。月检按 UTC 月末 28–31 日触发，再判断上海日期，非 1 日仅刷新看板。调度可能延迟或被跳过，同一并发组后到任务可能替换排队任务，可手动补跑。公开仓库长期无活动时 GitHub 可能暂停 schedule。
- 支持 md/txt/json/sql/csv。忽略 README.md 和 .gitkeep。删除、空文件、超过 2 MB、符号链接及疑似密钥等转人工。筛查不保证脱敏。文件名也会出现在日志。每个候选取最多 12 个字面词，5 篇相关笔记各取前 2000 字，来源取约 6000 字。长文、同义词、跨页冲突可能漏检。单项仅一项建议。无每轮条数上限，受运行时间、模型和 GitHub API 配额限制。
- 每完成一项保存进度，整轮成功后推进基准。失败查 Actions，再跑同一任务。分支已推送但 PR 未创建时，脚本核对原提交和内容，若不一致会停止，请人工核对并补建 PR。人工关闭的同一提案不会自动重开。多个修改同页的 PR 需要逐条处理冲突。硬中断可能留下 running，实际状态以 Actions 为准。
- CREATE 追加根索引，UPDATE 只替换唯一原文，LINK 只追加已有页面链接。月检只允许跳过或提问。冲突、拒绝、完全重复转 Issue，须按源文件与 Git 历史人工核对。Reviewer 是独立模型请求，不能代替平台审批。自动合并先验证 main 未变并锁定 PR 头 SHA，使用 squash；目标分支检查与合并并非原子操作。请配置分支规则，禁止绕过审批。用 GITHUB_TOKEN 产生的事件可能不会触发下游 CI，必要检查不满足时保留 PR。
- 长期运行注意进度文件增长。全历史统计成本随仓库增大。资料已进 main 后才会进入模型，请勿将不可信的工作流直接合入，笔记只作为证据。审核所有正文改动。

## 本地验证

Python 3.11+，在已提交的干净工作区运行。测试使用临时 Git 仓库、模拟模型和模拟 GitHub API。

    python3 -m unittest discover -s scripts
    python3 scripts/wiki.py

打开 public/index.html 查看预览。脚本入口见 [wiki.py](scripts/wiki.py)，调度见 [wiki.yml](.github/workflows/wiki.yml)。
