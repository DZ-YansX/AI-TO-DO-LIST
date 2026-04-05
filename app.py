"""
app.py — AI 日程规划师 Streamlit UI
仅负责界面展示和用户交互，所有业务逻辑调用 core/ 模块
"""
import streamlit as st
from core.llm_client import (
    get_provider_list, get_default_models, provider_needs_proxy,
    fetch_available_models, validate_api_key,
    DEFAULT_PROVIDER, DEFAULT_MODEL_ID, PROVIDERS,
)
from core.scheduler import generate_schedule
from utils.file_parser import parse_uploaded_file

# ══════════════════════════════════════════════════════════════════
#  页面配置
# ══════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="AI 日程规划师",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════
#  侧边栏 — AI 模型设置
# ══════════════════════════════════════════════════════════════════

with st.sidebar:
    st.header("⚙️ AI 模型设置")

    # ── 供应商选择 ────────────────────────────────────────────
    providers = get_provider_list()
    provider_names = [p["name"] for p in providers]
    provider_ids = [p["id"] for p in providers]

    selected_idx = st.selectbox(
        "选择 AI 供应商",
        range(len(providers)),
        format_func=lambda i: provider_names[i],
        index=0,
        help="选择你的 API 供应商。中国供应商（DeepSeek、智谱等）无需代理。",
    )
    selected_provider_id = provider_ids[selected_idx]
    selected_provider = providers[selected_idx]

    # ── API Key ───────────────────────────────────────────────
    api_key = st.text_input(
        "API Key",
        type="password",
        placeholder="输入你的 API Key",
        help="留空则使用 .env 文件中的默认 Key",
    )

    # ── 代理地址（仅海外供应商显示） ─────────────────────────
    proxy_url = ""
    if provider_needs_proxy(selected_provider_id):
        st.caption(f"⚠️ {selected_provider['name']} 是海外供应商，在中国大陆需要代理")
        proxy_url = st.text_input(
            "代理地址",
            placeholder="http://127.0.0.1:7890",
            help="留空则使用 .env 文件中的 PROXY_URL",
        )
    else:
        st.caption(f"✅ {selected_provider['name']} 是中国供应商，无需代理")

    # ── 模型选择 ──────────────────────────────────────────────
    st.divider()

    # 默认模型列表（OpenRouter 免费模型）
    if selected_provider_id == DEFAULT_PROVIDER:
        default_models = get_default_models()
    else:
        default_models = []

    # 获取在线模型列表按钮
    if st.button("🔄 获取可用模型列表", use_container_width=True):
        with st.spinner("正在获取模型列表..."):
            fetched = fetch_available_models(
                provider_id=selected_provider_id,
                api_key=api_key or None,
                proxy_url=proxy_url or None,
            )
            if fetched:
                st.session_state["fetched_models"] = fetched
                st.session_state["fetched_provider"] = selected_provider_id
                st.success(f"获取成功，共 {len(fetched)} 个模型")
            else:
                st.error("获取失败，请检查 API Key 和网络连接")

    # 决定使用哪个模型列表
    if (
        st.session_state.get("fetched_models")
        and st.session_state.get("fetched_provider") == selected_provider_id
    ):
        model_list = st.session_state["fetched_models"]
        model_source = "在线"
    elif default_models:
        model_list = default_models
        model_source = "预设"
    else:
        model_list = []
        model_source = ""

    if model_list:
        model_names = [m["name"] for m in model_list]
        model_ids = [m["id"] for m in model_list]
        selected_model_idx = st.selectbox(
            f"选择模型（{model_source}）",
            range(len(model_list)),
            format_func=lambda i: model_names[i],
        )
        selected_model = model_ids[selected_model_idx]
    else:
        selected_model = st.text_input(
            "模型 ID（手动输入）",
            placeholder="如 deepseek-chat",
            help="点击上方按钮获取模型列表，或手动输入模型 ID",
        )

    # ── 验证按钮 ──────────────────────────────────────────────
    st.divider()
    if st.button("✅ 验证 API Key", use_container_width=True):
        if not api_key:
            st.warning("请先输入 API Key")
        else:
            with st.spinner("验证中..."):
                valid, msg = validate_api_key(
                    selected_provider_id, api_key, proxy_url or None,
                )
                if valid:
                    st.success(msg)
                else:
                    st.error(msg)

# ══════════════════════════════════════════════════════════════════
#  主区域 — 标题
# ══════════════════════════════════════════════════════════════════

st.title("📅 AI 日程规划师")
st.markdown("上传课表、输入任务，AI 帮你安排得明明白白！")

# ══════════════════════════════════════════════════════════════════
#  输入区域
# ══════════════════════════════════════════════════════════════════

col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📋 任务输入")

    # 文字输入
    text_tasks = st.text_area(
        "输入你的任务和日程",
        placeholder=(
            "示例：\n"
            "周一 9:00-10:00 高等数学\n"
            "周三 14:00-16:00 大学英语\n"
            "背六级单词\n"
            "做数学练习题\n"
            "去健身房\n"
            "读完《三体》"
        ),
        height=200,
        help="直接输入文字。带时间的会被视为固定任务，不带时间的AI会帮你安排。",
    )

    # 文件上传
    st.subheader("📎 上传课表/计划文件")
    uploaded_files = st.file_uploader(
        "支持 Excel (.xlsx)、图片 (.png/.jpg) 或文本 (.txt) 格式",
        type=["xlsx", "xls", "png", "jpg", "jpeg", "bmp", "webp", "txt", "csv"],
        accept_multiple_files=True,
        help="可同时上传多个文件，例如课表图片 + 任务清单",
    )

    # 显示已上传文件
    if uploaded_files:
        for f in uploaded_files:
            st.caption(f"✅ {f.name} ({f.size / 1024:.1f} KB)")

with col2:
    st.subheader("✨ 特殊要求")
    user_requirements = st.text_area(
        "你的个性化要求（可选）",
        placeholder=(
            "示例：\n"
            "周末 10:00 前不要安排任务，我要睡懒觉\n"
            "22:00 后不安排高强度学习\n"
            "每天至少留 1 小时自由时间\n"
            "健身安排在下午"
        ),
        height=120,
    )

    # 信息提示
    st.info(
        "💡 **使用提示**\n\n"
        "- 在左侧直接输入任务文字，**或**上传文件，**或**两者都有\n"
        "- 带具体时间的（如「周一 9:00 高数」）= 固定任务，AI 不会变动\n"
        "- 不带时间的（如「背单词」）= 灵活任务，AI 帮你安排\n"
        "- 上传图片课表会自动调用视觉模型识别"
    )

# ══════════════════════════════════════════════════════════════════
#  生成按钮
# ══════════════════════════════════════════════════════════════════

st.divider()

generate_clicked = st.button(
    "🚀 开始智能排期",
    use_container_width=True,
    type="primary",
)

if generate_clicked:
    # ── 检查输入 ──────────────────────────────────────────────
    if not text_tasks and not uploaded_files:
        st.error("❌ 请至少输入任务文字或上传一个文件！")
        st.stop()

    if not selected_model:
        st.error("❌ 请选择或输入一个模型！")
        st.stop()

    # ── 组装 task_sources ─────────────────────────────────────
    task_sources = []

    # 文字来源
    if text_tasks and text_tasks.strip():
        task_sources.append({"type": "text", "content": text_tasks.strip()})

    # 文件来源
    if uploaded_files:
        for f in uploaded_files:
            try:
                parsed = parse_uploaded_file(f, f.name)
                task_sources.append(parsed)
            except Exception as e:
                st.warning(f"⚠️ 文件 {f.name} 解析失败: {e}")

    if not task_sources:
        st.error("❌ 没有有效的任务信息！")
        st.stop()

    # ── 调用排班 ──────────────────────────────────────────────
    with st.spinner("🤖 AI 正在为你规划日程，请稍候..."):
        try:
            result = generate_schedule(
                task_sources=task_sources,
                user_requirements=user_requirements,
                model=selected_model,
                provider_id=selected_provider_id,
                api_key=api_key or None,
                proxy_url=proxy_url or None,
            )
        except ValueError as e:
            st.error(f"❌ 排班失败：{e}")
            st.stop()
        except RuntimeError as e:
            st.error(f"❌ API 调用失败：{e}")
            st.stop()
        except Exception as e:
            st.error(f"❌ 未知错误：{e}")
            st.stop()

    # ── 显示过程消息 ──────────────────────────────────────────
    for msg in result.get("messages", []):
        if msg.startswith("✅"):
            st.success(msg)
        elif msg.startswith("❌"):
            st.error(msg)
        elif msg.startswith("⚠️"):
            st.warning(msg)
        else:
            st.info(msg)

    # ── 显示排班结果 ──────────────────────────────────────────
    schedule = result.get("schedule", [])

    if schedule:
        st.success(f"🎉 排期成功！共安排了 {len(schedule)} 个时间段")

        # 表格展示
        st.subheader("📊 你的日程表")

        # 构造表格数据
        table_data = []
        for item in schedule:
            row = {
                "⏰ 时间": item.get("time", ""),
                "📝 任务": item.get("task", ""),
                "🏷️ 类型": {
                    "fixed": "📌 固定",
                    "flexible": "🔄 灵活",
                    "break": "☕ 休息",
                }.get(item.get("type", ""), item.get("type", "")),
                "💡 理由": item.get("reason", ""),
            }
            table_data.append(row)

        st.table(table_data)

        # 详细卡片展示
        with st.expander("📋 详细视图", expanded=False):
            for i, item in enumerate(schedule):
                task_type = item.get("type", "flexible")
                if task_type == "fixed":
                    icon = "📌"
                elif task_type == "break":
                    icon = "☕"
                else:
                    icon = "📝"

                st.markdown(
                    f"**{icon} {item.get('time', '')}** — {item.get('task', '')}  \n"
                    f"_{item.get('reason', '')}_"
                )
                if i < len(schedule) - 1:
                    st.divider()
    else:
        st.warning("AI 没有返回有效的排班结果，请检查输入后重试。")