import streamlit as st

# 1. 设置网页的标题和说明
st.title("📅 我的 AI 专属日程规划师")
st.write("上传课程表，输入本周计划，AI 帮你把时间安排得明明白白！")

# 2. 积木A：造一个图片上传按钮
uploaded_image = st.file_uploader("👉 第一步：上传你的课程表图片", type=["png", "jpg", "jpeg"])

# 3. 积木B：造一个多行文本输入框
week_plan = st.text_area("👉 第二步：输入你本周的计划（例如：读完《三体》、去3次健身房、复习高数）")

# 4. 积木C：造一个单行文本输入框
special_rules = st.text_input("👉 第三步：你的特殊要求（例如：周六上午我要睡懒觉，别给我排任务！）")

# 5. 积木D：造一个“开始生成”按钮
if st.button("✨ 开始智能排期"):
    
    # 当用户点击按钮后，会执行这里的代码
    if uploaded_image and week_plan:
        st.info("正在呼叫 AI 跑腿小哥，请稍等...")
        
        # ⚠️ 这里是我们下一节课要填写的 AI 呼叫代码！
        # 今天我们先用一段假文字代替，看看网页效果
        st.success("排期成功！下面是 AI 为你生成的完美日程表：")
        st.write("（这里将来会显示真正的 AI 排班结果...）")
        
    else:
        st.error("别急！请先上传图片并填写计划！")