"""
llm_client.py — 多供应商大模型 API 通信层
支持：OpenRouter、DeepSeek、OpenAI、智谱、Moonshot、通义千问、自定义供应商
功能：客户端初始化、API 调用、重试、错误处理、模型列表获取、代理智能判断
"""
import os
import httpx
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════════
#  供应商注册表
#  is_chinese=True → 中国供应商，无需代理
#  is_chinese=False → 海外供应商，在中国大陆需要代理
# ══════════════════════════════════════════════════════════════════
PROVIDERS = {
    "openrouter": {
        "name": "OpenRouter（聚合平台）",
        "base_url": "https://openrouter.ai/api/v1",
        "is_chinese": False,
        "extra_headers": {
            "HTTP-Referer": "https://github.com/DZ-YansX",
            "X-Title": "AI TODO LIST",
        },
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "is_chinese": True,
        "extra_headers": {},
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "is_chinese": False,
        "extra_headers": {},
    },
    "zhipu": {
        "name": "智谱AI (GLM)",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "is_chinese": True,
        "extra_headers": {},
    },
    "moonshot": {
        "name": "Moonshot (Kimi)",
        "base_url": "https://api.moonshot.cn/v1",
        "is_chinese": True,
        "extra_headers": {},
    },
    "qwen": {
        "name": "通义千问 (Qwen)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "is_chinese": True,
        "extra_headers": {},
    },
}

# ── 默认供应商和模型（OpenRouter 免费模型） ──────────────────────
DEFAULT_PROVIDER = "openrouter"
DEFAULT_MODELS = [
    {"id": "google/gemini-2.0-flash-001", "name": "Gemini 2.0 Flash (免费)"},
    {"id": "deepseek/deepseek-chat-v3-0324", "name": "DeepSeek V3 0324 (免费)"},
    {"id": "meta-llama/llama-4-maverick:free", "name": "Llama 4 Maverick (免费)"},
    {"id": "qwen/qwen3-235b-a22b:free", "name": "Qwen3 235B (免费)"},
    {"id": "mistralai/mistral-small-3.1-24b-instruct:free", "name": "Mistral Small 3.1 (免费)"},
]
DEFAULT_MODEL_ID = DEFAULT_MODELS[0]["id"]

# ── 各供应商的视觉模型回退表 ──────────────────────────────────────
# 当用户选择的模型不支持视觉时，自动切换到该供应商的视觉模型
VISION_FALLBACK_MODELS = {
    "openrouter": "google/gemini-2.0-flash-001",  # Gemini 原生支持视觉
    "openai": "gpt-4o-mini",
    "zhipu": "glm-4v",
    "qwen": "qwen-vl-max",
    "moonshot": None,   # Moonshot 暂不支持视觉
    "deepseek": None,   # DeepSeek 暂不支持视觉
}


# ══════════════════════════════════════════════════════════════════
#  供应商信息查询
# ══════════════════════════════════════════════════════════════════

def get_provider_list() -> list[dict]:
    """返回所有支持的供应商列表 [{"id": "openrouter", "name": "...", "is_chinese": bool}]"""
    return [
        {"id": pid, "name": p["name"], "is_chinese": p["is_chinese"]}
        for pid, p in PROVIDERS.items()
    ]


def provider_needs_proxy(provider_id: str) -> bool:
    """判断该供应商是否需要代理（海外供应商 = True）"""
    provider = PROVIDERS.get(provider_id)
    if provider is None:
        return True  # 未知供应商，保守要求代理
    return not provider["is_chinese"]


def get_default_models() -> list[dict]:
    """返回预设的 5 个免费/低价模型列表（OpenRouter）"""
    return DEFAULT_MODELS.copy()


# ══════════════════════════════════════════════════════════════════
#  客户端构建
# ══════════════════════════════════════════════════════════════════

def _build_client(
    provider_id: str = DEFAULT_PROVIDER,
    api_key: str | None = None,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
) -> OpenAI:
    """
    构建 OpenAI 兼容客户端

    参数:
        provider_id: 供应商 ID（如 "deepseek", "openai"）
        api_key: API Key，为 None 则从 .env 的 OPENROUTER_API_KEY 读取
        proxy_url: 代理地址，为 None 则从 .env 读取（仅海外供应商实际使用）
        custom_base_url: 自定义 base_url（覆盖供应商默认值）
    """
    provider = PROVIDERS.get(provider_id, PROVIDERS[DEFAULT_PROVIDER])
    base_url = custom_base_url or provider["base_url"]
    key = api_key or os.getenv("OPENROUTER_API_KEY", "")

    # 仅海外供应商需要代理
    http_client = None
    if not provider.get("is_chinese", False):
        proxy = proxy_url or os.getenv("PROXY_URL", "")
        if proxy:
            http_client = httpx.Client(proxies=proxy)

    return OpenAI(
        base_url=base_url,
        api_key=key,
        http_client=http_client,
    )


# ══════════════════════════════════════════════════════════════════
#  API 调用
# ══════════════════════════════════════════════════════════════════

def call_llm(
    messages: list[dict],
    model: str = DEFAULT_MODEL_ID,
    temperature: float = 0.1,
    provider_id: str = DEFAULT_PROVIDER,
    api_key: str | None = None,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
    max_retries: int = 2,
) -> str:
    """
    调用大模型 API，返回 AI 回复的纯文本。

    参数:
        messages: OpenAI 格式的消息列表
        model: 模型 ID
        temperature: 采样温度
        provider_id: 供应商 ID
        api_key: 用户自定义 API Key
        proxy_url: 代理地址
        custom_base_url: 自定义 base_url
        max_retries: 最大重试次数

    返回: AI 回复的纯文本字符串
    异常: RuntimeError — API 调用失败时抛出
    """
    client = _build_client(provider_id, api_key, proxy_url, custom_base_url)
    provider = PROVIDERS.get(provider_id, PROVIDERS[DEFAULT_PROVIDER])
    extra_headers = provider.get("extra_headers", {})

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            kwargs = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
            }
            if extra_headers:
                kwargs["extra_headers"] = extra_headers

            response = client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                continue

    raise RuntimeError(f"API 调用失败（已重试 {max_retries} 次）: {last_error}")


def get_vision_model(
    provider_id: str = DEFAULT_PROVIDER,
    current_model: str | None = None,
) -> tuple[str | None, str]:
    """
    获取该供应商可用的视觉模型。

    返回: (model_id, message)
        - model_id: 视觉模型 ID，None 表示该供应商不支持视觉
        - message: 给用户的提示信息
    """
    fallback = VISION_FALLBACK_MODELS.get(provider_id)

    if fallback is None:
        provider_name = PROVIDERS.get(provider_id, {}).get("name", provider_id)
        return None, f"{provider_name} 暂不支持视觉模型，请上传 Excel 或文字格式的课表"

    if current_model and current_model == fallback:
        return current_model, ""

    provider_name = PROVIDERS.get(provider_id, {}).get("name", provider_id)
    return fallback, f"已自动切换至视觉模型 {fallback}（原模型不支持图片识别）"


def call_vision_llm(
    text_prompt: str,
    image_base64: str,
    image_mime_type: str = "image/png",
    model: str | None = None,
    provider_id: str = DEFAULT_PROVIDER,
    api_key: str | None = None,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
    max_retries: int = 2,
) -> tuple[str, str]:
    """
    调用视觉大模型 API，发送图片 + 文字提示。

    参数:
        text_prompt: 文字指令（如 "请从图片中识别课表内容"）
        image_base64: 图片的 base64 编码
        image_mime_type: 图片 MIME 类型
        model: 指定模型（为 None 则自动选视觉模型）
        其余参数同 call_llm

    返回: (ai_reply, switch_message)
        - ai_reply: AI 的回复文本
        - switch_message: 模型切换提示（空字符串表示未切换）
    """
    # 自动选择视觉模型
    vision_model, switch_msg = get_vision_model(provider_id, model)
    if vision_model is None:
        raise RuntimeError(switch_msg)

    # 构造多模态消息（OpenAI Vision API 格式）
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": text_prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{image_mime_type};base64,{image_base64}",
                    },
                },
            ],
        }
    ]

    reply = call_llm(
        messages=messages,
        model=vision_model,
        temperature=0.1,
        provider_id=provider_id,
        api_key=api_key,
        proxy_url=proxy_url,
        custom_base_url=custom_base_url,
        max_retries=max_retries,
    )

    return reply, switch_msg


# ══════════════════════════════════════════════════════════════════
#  模型列表获取（通用 OpenAI 兼容 /v1/models 端点）
# ══════════════════════════════════════════════════════════════════

def fetch_available_models(
    provider_id: str = DEFAULT_PROVIDER,
    api_key: str | None = None,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
) -> list[dict]:
    """
    通过 OpenAI 兼容的 /models 端点获取该供应商可用的模型列表。
    大多数供应商（OpenRouter、DeepSeek、OpenAI、Moonshot、通义千问）
    都支持此端点。

    返回: [{"id": "model-id", "name": "显示名称"}, ...]
    """
    try:
        client = _build_client(provider_id, api_key, proxy_url, custom_base_url)
        models_response = client.models.list()

        models = []
        for m in models_response.data:
            model_id = m.id
            # 优先用 name 属性，没有就用 id
            model_name = getattr(m, "name", None) or model_id
            models.append({"id": model_id, "name": model_name})

        # 按 id 排序方便查找
        models.sort(key=lambda x: x["id"])
        return models

    except Exception as e:
        print(f"⚠️ 获取模型列表失败 ({provider_id}): {e}")
        return []


def validate_api_key(
    provider_id: str,
    api_key: str,
    proxy_url: str | None = None,
    custom_base_url: str | None = None,
) -> tuple[bool, str]:
    """
    验证 API Key 是否有效（尝试获取模型列表）。

    返回: (is_valid, message)
    """
    if not api_key or not api_key.strip():
        return False, "API Key 不能为空"

    needs_proxy = provider_needs_proxy(provider_id)
    if needs_proxy and not proxy_url and not os.getenv("PROXY_URL", ""):
        return False, f"{PROVIDERS.get(provider_id, {}).get('name', provider_id)} 是海外供应商，需要填写代理地址"

    models = fetch_available_models(provider_id, api_key, proxy_url, custom_base_url)
    if models:
        return True, f"验证成功，共 {len(models)} 个可用模型"
    else:
        return False, "验证失败：无法获取模型列表，请检查 API Key 和网络"
