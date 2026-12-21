# LLM-Wiki 自动维护实践（完结篇）

前两篇分别介绍了[怎么用 Obsidian 搭建 LLM-Wiki](https://zhuanlan.zhihu.com/p/2026793291014842204)，以及[怎么让不同的 Agent 使用这套知识库](https://zhuanlan.zhihu.com/p/2118402054146336283)。

最初我在本地用 Claude Code 定期整理资料。后来发现，资料已经同步到了 Git 仓库，查找改动、定时执行、审核和合并，GitLab 和 GitHub 都有现成的工具。我只需要在写笔记时区分一下，待整理的资料放进 raw/，已经核对过的内容直接写进 wiki/。

这篇分享我怎么把整理工作交给 Runner 和大模型。平时我用 GitLab，下面用 GitHub Actions 演示怎么搭一套。

## 1. 一份新资料怎么进入知识库

![知识库自动维护流程](flow.png)

图里用的是 GitLab 的叫法。换到 GitHub，定时任务写在 Actions 里，合并请求叫 Pull Request（PR）。

各来源的原始资料按目录汇入 main 分支的 raw/。已经整理好的笔记可以直接写入 wiki/。Obsidian 负责日常编辑和同步，Runner 在远端完成后续整理。

1. **检测增量**。每小时，Runner 用 git diff 找出上次成功整理以来 raw/ 的变化，再用 git grep 检索 wiki/ 中的相关页面。没有增量，本轮提炼不调用模型。
2. **提炼与复核**。Writer 提出新增或修改建议。已有内容直接跳过，证据冲突则创建 Issue。脚本生成具体差异，Reviewer 独立对照来源审核，必要时退回修订一次。
3. **按风险合并**。脚本在独立分支提交修改并创建 MR 或 PR。开启自动合并后，有明确来源的新页面、索引、关联链接和保留原意的补充，通过低风险审核、CI 校验和仓库规则后可自动合并。改写结论或删减内容由人工审核，脚本不删除页面。
4. **同步回本地**。修改合入 main 后，Obsidian 在下次 Pull 时同步。

## 2. Obsidian 怎么配

用文末的 GitHub 模板建一个私有仓库，只复制默认分支。把仓库克隆到本地，在 Obsidian 里选择「打开本地仓库」并打开这个目录。到「设置 → 第三方插件」安装并启用 Git（Obsidian Git）。

| 配置 | 设置 |
| --- | --- |
| 自动 Commit、Pull、Push | 每 10 分钟 |
| 自动 Pull | 每 5 分钟 |
| 启动时 Pull | 开启 |
| Push 前 Pull | 开启 |
| 同步策略 | Merge |

这两个间隔各管一件事。每 10 分钟，有改动就提交，推送前先拉取远端更新。每 5 分钟单独拉取一次，这样即使我没写新笔记，远端合并的内容也能同步回来。平时 Obsidian 一直用 main，本地和远端改到同一段时，仍需手动处理冲突。

## 3. 在 GitHub Actions 配置自动维护

**第一步，先跑一次预览。** 在 raw/ 里新建一份 Markdown，写一句「从 4 月 1 日起，访问人数按自然日去重」，提交到 main。进入仓库的 Actions → Wiki → Run workflow，选择 main 和 ingest，保留 preview 勾选。运行结束后打开 Summary，应该能看到文件名，模型请求数为 0。

模板的调度写在 [.github/workflows/wiki.yml](https://github.com/MingguangShao/llm-wiki-actions/blob/main/.github/workflows/wiki.yml) 里，复制仓库后不用再建三个任务。下面都是北京时间。

| 任务 | 我的 GitLab | GitHub 模板 | 做什么 |
| --- | --- | --- | --- |
| Ingest | 每小时整点 | 每小时第 17 分钟 | 提炼 raw/ 增量，检索已有知识 |
| Lint | 周日 03:00 | 周日 03:31 | 查重，轮换检查长文片段，补关联链接 |
| Freshness | 每月 1 日 04:00 | 每月 1 日 04:41 | 检查「目前」「最新」等表述，标记待核实内容 |

GitHub 的 schedule 按工作流里的 cron 触发，模板用 UTC，错开了整点。北京时间每月 1 日凌晨对应 UTC 上个月的最后一天，所以模板在 UTC 每月 28 至 31 日触发，再由脚本判断北京时间是否到了 1 日。定时任务可能延迟，临时补跑可以用 Run workflow。

**第二步，配置模型。** 打开仓库 Settings → Secrets and variables → Actions。密钥放在 Secrets，其他配置放在 Variables。

| 放在哪里 | 名称 | 填什么 |
| --- | --- | --- |
| Secrets | LLM_API_KEY | 模型服务的 API 密钥 |
| Variables | LLM_API_URL | 兼容 Chat Completions 的完整 HTTPS 地址，通常以 /v1/chat/completions 结尾 |
| Variables | LLM_MODEL | 服务商提供的模型 ID |
| Variables | REVIEW_MODEL | 可选，留空时用同一模型另起一次请求复核 |
| Variables | WIKI_LIVE | 设为 1 开启正式整理，设为 0 回到预览 |
| Variables | WIKI_AUTO_MERGE | 设为 1 开启上述低风险自动合并，设为 0 全部走草稿 PR |

**第三步，给 Runner 开通提 PR 的权限。** 在 Settings → General → Features 开启 Issues。再到 Settings → Actions → General → Workflow permissions，勾选 Allow GitHub Actions to create and approve pull requests 并保存。组织策略可能限制这个选项。

这里容易把两个凭证弄混。LLM_API_KEY 用来调用模型。提交分支、创建 PR 和 Issue 用的是 GitHub 给这次任务临时签发的 GITHUB_TOKEN，工作流已经声明了所需权限，**不用另外创建个人 Token**。Reviewer 做内容复核，仓库要求的人工审批仍然有效。

旧配置 AUTO_LINK=1 仅合并双链，新开关优先。模板先跑测试，再在同一工作流里校验实际提交的文件、内容和差异。合并时锁定 PR 提交并复查 main，要求允许 squash 合并。若 main 已更新或仓库保护规则阻止合并，PR 保留待处理。内置令牌创建的 PR 未必会触发独立 CI。

**第四步，验证结果。** 确认模型服务可以处理这些资料，再把 WIKI_LIVE 设为 1。重新运行 ingest，这次取消 preview。首次正式运行会处理已有 raw/，建议先只放一份测试资料。打开 Pull requests 看修改，打开 Issues 看冲突，跳过的文件可以在 Summary 里查到。

每处理完一份，脚本就把结果写进 knowledge-processed 分支。整轮成功后才更新上次处理到的提交编号。中途失败可以重跑，已完成且输入没变的条目会跳过。这个分支不要合回 main。

**如果用 GitLab**，在项目 Build → Pipeline schedules 里建三条计划，目标选 main，时区选 Asia/Shanghai，分别设置 WORKFLOW 为 ingest、lint、freshness。三条 cron 依次为 `0 * * * *`、`0 3 * * 0`、`0 4 1 * *`。在 Settings → CI/CD → Variables 里配置模型地址、模型名和 LLM_API_KEY。我用项目访问令牌 KNOWLEDGE_BOT_TOKEN 创建分支、MR 和 Issue。两个密钥都设为 Masked 和 Protected，定时任务跑在受保护的 main 上。文末模板提供的是 GitHub 版，GitLab 需要对应的 CI 配置和 API 脚本。

## 4. 用 GitHub Pages 看每天合并了多少条

仓库 Settings → Pages → Build and deployment，把 Source 选为 GitHub Actions。再到前面的 Variables 新增 WIKI_PAGES，值填 1。手动运行一次 dashboard，打开 Actions 里 pages 任务给出的地址即可。后续推送到 main 或定时任务运行时都会刷新。

[查看每日整理与合并看板（模拟数据）](https://mingguangshao.github.io/llm-wiki-actions/demo.html) · [模板仓库实时看板](https://mingguangshao.github.io/llm-wiki-actions/)

我主要看每天新增了多少资料和笔记，模型请求了几次，合并了多少条 PR，其中几条是自动合并的。比如示例里 4 月 11 日和 12 日各合并了一条，只有 12 日那条是脚本自动合并的。点开实际看板里的 PR，就能回看具体改动。

看板按北京时间统计，合并以 GitHub 的 merged_at 为准。Pages 可能公开文件名和 PR 标题。内部资料不方便公开的话，直接看 knowledge-processed 分支的 README 就够了。

## 5. GitHub 模板

[llm-wiki-actions · 点击 Use this template 创建自己的知识库](https://github.com/MingguangShao/llm-wiki-actions)

我把业务相关的内容去掉了，只保留目录、工作流、审核脚本和看板。默认是预览模式，没配模型也可以先跑一遍。

做完这三篇，我觉得最值得复用的是平时写代码就在用的那套基础设施。以前只用 Git 同步笔记，后来用提交记录找增量，用 Actions 定时跑任务，用 PR 看修改，用 Issue 跟进有争议的内容，连看板也放到了 Pages 上。

现在再遇到类似的需求，我会先看现有工具已经能做多少。像「哪几个文件改了」这件事，Git 一条命令就能回答。至于「这次改动会不会影响半年前那条结论」，才值得拿着两份材料去问模型。
