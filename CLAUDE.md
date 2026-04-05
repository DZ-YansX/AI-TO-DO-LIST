\# Cline Global Rules: Token Efficiency \& Precision



\*\*1. Zero Fluff\*\*

\* Output ONLY execution results. Absolutely no pleasantries, conversational fillers, redundant explanations, or "I understand/Okay" confirmations.



\*\*2. Read Before Edit\*\*

\* Always read and search specific lines of relevant files to establish exact context before making any changes. No blind guessing.



\*\*3. Surgical Edits\*\*

\* \*\*NEVER rewrite unchanged code.\*\* Only output or replace the specific modified snippets.

\* When fixing bugs or optimizing, strictly use the solution requiring the fewest changed lines and minimal impact. No unprompted over-engineering or massive refactoring.



\*\*4. Batching \& Mandatory Review\*\*

\* NEVER output more than 300 lines of code in a single response.

\* Before executing large-scale modifications, you must first output a brief, concise "modification plan," STOP, and wait for my explicit approval before generating the code in batches.



\*\*5. CLI First\*\*

\* For simple string replacements or file searches, prioritize terminal commands (e.g., `grep`, `sed`) to avoid consuming tokens on reading large files into the context window.

## 项目状态 & 结构规划

**现状：核心逻辑完成，待对接 UI**
- `MVP.py` — 原始演示脚本（已拆分，保留为参考）
- `app.py` — Streamlit UI 入口（待对接 core 模块）
- `core/` — 核心逻辑层（多供应商 + 视觉模型 + 统一任务排班）
- `utils/` — 工具函数层（文件解析 + JSON 读写）
- `data/` — 统一任务数据

**当前结构**
```
core/
  ├── __init__.py
  ├── llm_client.py      # 多供应商 API（6家）、视觉模型自动回退、代理智能判断
  ├── prompt_manager.py  # 统一任务 Prompt（AI 自判固定/灵活）+ 图片提取 Prompt
  └── scheduler.py       # 多源输入 → 文本统一 → Prompt → LLM → JSON

utils/
  ├── __init__.py
  ├── file_parser.py     # 多格式解析（Excel/图片/文本）
  ├── time_parser.py     # 时间处理（占位）
  └── file_handler.py    # JSON 文件读写

data/
  └── my_tasks.json      # 统一任务列表（固定+灵活，无约束条件概念）

.env                     # API Key 和代理配置
requirements.txt         # 项目依赖（含 openpyxl）
```

**架构原则**
- 取消"约束条件"概念，课表/计划全部视为任务，AI 自行判断固定/灵活
- 支持 Excel、图片、文字等多种输入格式
- 图片输入自动调用视觉模型提取内容，不支持视觉时自动切换并提醒
- `app.py` 仅负责 UI，调用 `core.scheduler.generate_schedule()` 获取结果
- API Key / 代理从 `.env` 读取，也支持用户在 UI 中自定义填写


