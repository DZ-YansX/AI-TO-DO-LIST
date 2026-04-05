"""
scheduler.py — 排班核心逻辑
组装调用链：多源输入 → 文本统一 → Prompt → LLM → JSON 解析

设计理念：
- 接收多种来源的任务信息（文字、Excel解析文本、图片）
- 图片自动调用视觉模型提取内容
- 统一拼接为任务文本后，交给 AI 排班
"""
import json
from core.prompt_manager import build_schedule_prompt, build_image_extract_prompt
from core.llm_client import (
    call_llm, call_vision_llm,
    DEFAULT_MODEL_ID, DEFAULT_PROVIDER,
)


def _extract_text_from_image(
    image_base64: str,
    image_mime_type: str,
    model: str | None,
    provider_id: str,
    api_key: str | None,
    proxy_url: str | None,
    custom_base_url: str | None,
) -> tuple[str, str]:
    """
    用视觉模型从图片中提取课表/日程文本。

    返回: (extracted_text, switch_message)
    """
    extract_prompt = build_image_extract_prompt()
    reply, switch_msg = call_vision_llm(
        text_prompt=extract_prompt,
        image_base64=image_base64,
        image_mime_type=image_mime_type,
        model=model,
        provider_id=provider_id,
        api_key=api_key,
        proxy_url=proxy_url,
        custom_base_url=custom_base_url,
    )
    return reply, switch_msg


def generate_schedule(
    task_sources: list[dict],
    user_requirements: str = "",
    model: str = DEFAULT_MODEL_ID,
    provider_id: str = DEFAULT_PROVIDER,
    api_key: str | None = None,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
) -> dict:
    """
    生成日程安排（端到端完整流程）

    参数:
        task_sources: 任务来源列表，每项格式：
            文字来源: {"type": "text", "content": "周一9:00高数...做题...背单词"}
            图片来源: {"type": "image", "content": "<base64>", "mime_type": "image/png"}
        user_requirements: 用户特殊要求（如 "周末10:00前不安排"）
        model: 模型 ID
        provider_id: 供应商 ID
        api_key: 用户自定义 API Key
        proxy_url: 代理地址
        custom_base_url: 自定义 base_url

    返回:
        {
            "schedule": list[dict],     # 排班结果
            "messages": list[str],      # 过程提示信息（如模型切换提示）
        }

    异常:
        ValueError: AI 返回的内容无法解析为 JSON
        RuntimeError: API 调用失败 / 供应商不支持视觉
    """
    all_text_parts = []
    messages = []  # 收集过程中的提示信息

    # ── 第 1 步：处理所有任务来源，统一为文本 ──────────────────
    for i, source in enumerate(task_sources):
        source_type = source.get("type", "text")

        if source_type == "text":
            content = source.get("content", "").strip()
            if content:
                all_text_parts.append(content)

        elif source_type == "image":
            image_b64 = source.get("content", "")
            mime_type = source.get("mime_type", "image/png")

            if not image_b64:
                messages.append(f"⚠️ 第 {i+1} 个图片来源为空，已跳过")
                continue

            try:
                extracted, switch_msg = _extract_text_from_image(
                    image_base64=image_b64,
                    image_mime_type=mime_type,
                    model=model,
                    provider_id=provider_id,
                    api_key=api_key,
                    proxy_url=proxy_url,
                    custom_base_url=custom_base_url,
                )
                if switch_msg:
                    messages.append(switch_msg)
                if extracted:
                    all_text_parts.append(f"【从图片识别的内容】\n{extracted}")
                    messages.append("✅ 图片内容识别成功")
            except RuntimeError as e:
                messages.append(f"❌ 图片识别失败: {e}")

        else:
            messages.append(f"⚠️ 未知来源类型 '{source_type}'，已跳过")

    # 检查是否有有效内容
    if not all_text_parts:
        raise ValueError("没有有效的任务信息。请至少输入一些任务或上传课表文件。")

    # ── 第 2 步：拼接全部任务文本 ─────────────────────────────
    all_tasks_text = "\n\n".join(all_text_parts)

    # ── 第 3 步：组装 prompt ──────────────────────────────────
    prompt = build_schedule_prompt(all_tasks_text, user_requirements)

    # ── 第 4 步：调用 LLM 排班 ───────────────────────────────
    ai_reply = call_llm(
        messages=[{"role": "user", "content": prompt}],
        model=model,
        provider_id=provider_id,
        api_key=api_key,
        proxy_url=proxy_url,
        custom_base_url=custom_base_url,
    )

    # ── 第 5 步：解析 JSON ───────────────────────────────────
    try:
        schedule_list = json.loads(ai_reply)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"AI 返回的内容无法解析为 JSON（格式幻觉）。\n"
            f"原始回复: {ai_reply}\n"
            f"解析错误: {e}"
        )

    if not isinstance(schedule_list, list):
        raise ValueError(f"AI 返回的不是 JSON 数组，而是: {type(schedule_list)}")

    return {
        "schedule": schedule_list,
        "messages": messages,
    }
