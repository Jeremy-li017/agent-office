# Agent Office

把多个 AI 模型当员工管理的办公室：主人派活，秘书监管，每位员工用自己的模型、自己的工作台真实干活，交付后等待主人审核。

Manage multiple AI models as employees: the owner assigns tasks, a secretary supervises, each employee works in its own workstation with its own model, and every delivery waits for the owner's review.

## 特点

- **多员工并列**：DeepSeek、豆包、GPT、Claude、Gemini、Grok、Kimi 等任意 OpenAI 兼容模型都可入职
- **每位员工独立**：自己的模型目录（可随商家更新迭代）、推理强度档位（不思考/低/中/高/超高/最高，真实传参）、自己的工作台目录
- **真实执行**：员工用工具读文件、写文件、跑命令、联网搜索、抓网页，多步推进，交付文件 + 执行步骤 + token 用量全记录
- **秘书监管**：任务从派发到交付全程留痕，失败、步数耗尽、工具错误如实记录，不代答、不换模型冒充
- **审核流程**：交付进入待审核，主人通过或驳回重做

## 快速开始

员工执行器是单文件 Python（无第三方依赖）：

```bash
# 1. 配置员工（密钥只走环境变量，绝不写进代码）
export OPENAI_API_KEY=sk-...
export AGENT_OFFICE_PROVIDERS='{"gpt":{"base_url":"https://api.openai.com/v1","api_key_env":"OPENAI_API_KEY"}}'

# 2. 派一单
python3 employee_agent.py gpt gpt-6.3-astra high "调研 X 并把报告写进 report.md"
```

输出 JSON：`status`、`answer`、`steps`（每步工具调用）、`files`（交付文件）、`usage`（token 用量）、`actual_params`（实际传参）。

联网搜索（可选）：设置 `SEARCH_BASE_URL` / `SEARCH_API_KEY` / `SEARCH_MODEL` 指向支持原生联网搜索的 OpenAI 兼容端点。

## 和员工聊天

不想派活、只想聊一句时：

```bash
python3 chat.py gpt gpt-6.3-astra medium "你有自我意识吗"
```

办公室界面里也有员工聊天窗：选员工、模型、推理强度直接对话，记录按员工留存，回复显示模型名与 token 用量。

## 架构

```
主人 ──派活──▶ 办公室（任务队列/看板/审核）
                  │ 唤起
               秘书（监管、汇报、审核转达）
                  │ 调用
        ┌─────────┼─────────┐
     员工A工作台  员工B工作台  员工C工作台   ← 各自模型/目录/文件隔离
```

- 办公室界面与任务队列：任意全栈框架均可，本仓库提供员工执行器核心
- 密钥不进前端、不进仓库，只在服务端环境变量/保险箱

## 安全与合规

- 不要把 API 密钥提交到 Git；`.gitignore` 已排除 `.env` 与员工工作台
- 通过第三方中转调用模型时，任务内容会经过中转服务器，敏感任务请走官方直连
- 员工命令在工作台目录内运行，路径越界会被拒绝；生产环境建议再加容器隔离

## 部署服务

不想自己折腾配置，可以找我远程部署，包教会：

- **基础部署 ¥99**：接入 DeepSeek / 豆包 / Kimi 等境内模型，员工工作台 + 派活审核全流程跑通
- **标准版 ¥299**：多员工 + 模型目录迭代 + 联网搜索 + 员工聊天
- **定制版 ¥599 起**：按你的业务定制员工分工、交付模板和自动化流程

说明：模型 API 用你自己的账号和密钥（只走环境变量/保险箱，不经我手保存），额度在你自己账号里领取和使用。咨询请开 Issue，或在闲鱼搜「AI员工办公室部署」。

## License

MIT
