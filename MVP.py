import json
from openai import OpenAI
import httpx
proxy_url="代理https://..."
custom_http_client=httpx.Client(proxies=proxy_url)
#1、用户输入要求
fixed_schedule="9:00-10:00高数，18：00-19:00英语，20:00-21:00体育"
new_tasks="6级，做题，玩游戏"
user_preference="周末10：00前不安排，22：00后不安排高强度任务"
# 2. 组装发给大模型的 Prompt
system_prompt = f"""
你是一个专业的时间规划助手。你的任务是根据用户的已有日程和新任务，安排今天剩余的时间。

【用户信息】
已有固定日程：{fixed_schedule}
需要安排的新任务：{new_tasks}
用户偏好：{user_preference}

【严格要求】
1. 绝对不能在“固定日程”的时间段内安排新任务。
2. 任务安排要合理，留出通勤或休息时间。
3. 【关键】你必须且只能输出一个合法的 JSON 数组格式！绝对不要输出任何 markdown 标记（比如 ```json ），也绝对不要输出任何解释性废话。

【JSON输出格式示例】
[
    {{"time": "08:00-09:00", "task": "背四级单词", "reason": "早上记忆力好"}},
    {{"time": "10:00-12:00", "task": "高数课", "reason": "固定日程"}}
]
"""

client=OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key="",
    http_client=custom_http_client,
)
print("正在通过代理呼叫 OpenRouter，请稍候...")

# 调用 API
response = client.chat.completions.create(
    model="", 
    messages=[
        {"role": "user", "content": system_prompt}
    ],
    temperature=0.1,
    
    # OpenRouter 官方建议带上这两个请求头，用于在他们后台显示你的应用名称（可选但推荐）
    extra_headers={
        "HTTP-Referer": "https://github.com/DZ-YansX", # 你的网站或项目主页（可随便写）
        "X-Title": "AI TODO LIST" # 你的应用名字
    }
)

# 获取 AI 返回的纯文本
ai_reply = response.choices[0].message.content
print("\n--- AI 的原始回复 ---")
print(ai_reply)
print("-----------------------\n")

# 4. 解析 JSON 并渲染成表格
try:
    # 尝试把纯文本字符串转成 Python 列表
    schedule_list = json.loads(ai_reply)
    
    print("\n🎉 恭喜！解析成功，为你生成今日计划表：")
    print("-" * 50)
    print(f"| {'时间段':<15} | {'任务安排':<15} | {'安排理由':<15} |")
    print("-" * 50)
    
    # 遍历列表，打印出表格
    for item in schedule_list:
        print(f"| {item['time']:<15} | {item['task']:<15} | {item['reason']:<15} |")
    print("-" * 50)

except json.JSONDecodeError:
    # 如果 AI 不听话，输出了非 JSON 内容，程序会走到这里来兜底
    print("\n❌ 糟糕！解析失败。大模型没有严格按照 JSON 格式输出，它说的话是：")
    print(ai_reply)
    print("这在 AI 开发中叫 '格式幻觉'，我们需要去优化 Prompt！")