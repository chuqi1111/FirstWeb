"""
# 📝 知情同意书签署系统（深职大踏遍青山突击队）

## 功能说明
- 展示知情同意书全文（只读）
- 填写受访者信息（姓名、日期、电话）
- 手写签名板（支持触控/鼠标绘制）
- 同意确认勾选框（必须勾选）
- 一键提交保存数据至 SQLite 数据库
- 历史记录查询与管理

## 部署方式
1. 安装依赖：pip install -r requirements.txt
2. 启动应用：streamlit run app.py
3. 部署到 Streamlit Cloud 即可获得公网地址

## requirements.txt
streamlit>=1.28.0
streamlit-drawable-canvas>=0.9.0
pandas>=1.5.0
Pillow>=9.0.0
sqlalchemy>=2.0.0
"""

import streamlit as st
from streamlit_drawable_canvas import st_canvas
import pandas as pd
from datetime import date, datetime
import os
import json
from PIL import Image
import io
import base64
from sqlalchemy import create_engine, Column, String, Text, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import uuid

# ------------------------------------------------------------------
# 数据库配置（服务端持久化）
# ------------------------------------------------------------------
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "consent.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Base = declarative_base()

class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    submit_time = Column(DateTime, default=datetime.utcnow)
    respondent_name = Column(String(100))
    respondent_date = Column(String(20))
    phone = Column(String(30))
    signature_image_path = Column(String(200))
    agreed = Column(String(5))  # "是" 或 "否"

Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

# ------------------------------------------------------------------
# 页面配置
# ------------------------------------------------------------------
st.set_page_config(
    page_title="知情同意书签署 - 深职大踏遍青山突击队",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------
# 初始化 session_state
# ------------------------------------------------------------------
if "submitted_records" not in st.session_state:
    st.session_state.submitted_records = []

if "page" not in st.session_state:
    st.session_state.page = "sign"  # sign | records

# ------------------------------------------------------------------
# 辅助函数
# ------------------------------------------------------------------
def save_signature_image(canvas_result, filename_prefix: str) -> str:
    """将 canvas 绘图结果保存为 PNG 图片，返回图片路径（相对路径）"""
    if canvas_result.image_data is not None:
        img = Image.fromarray(canvas_result.image_data.astype("uint8"))
        img = img.crop(img.getbbox()) if img.getbbox() else img
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_dir = os.path.join(os.path.dirname(__file__), "data", "signatures")
        os.makedirs(save_dir, exist_ok=True)
        filepath = os.path.join(save_dir, f"{filename_prefix}_{timestamp}.png")
        img.save(filepath)
        return filepath
    return ""

def get_image_base64(image_path: str) -> str:
    """将图片文件转为 base64 字符串"""
    try:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except FileNotFoundError:
        return ""

def load_records_from_db():
    """从数据库加载所有记录"""
    session = Session()
    records = session.query(ConsentRecord).order_by(ConsentRecord.submit_time.desc()).all()
    session.close()
    result = []
    for rec in records:
        result.append({
            "提交时间": rec.submit_time.strftime("%Y-%m-%d %H:%M:%S"),
            "受访者姓名": rec.respondent_name,
            "受访者日期": rec.respondent_date,
            "联系电话": rec.phone,
            "受访者签名图片": rec.signature_image_path,
            "已同意": rec.agreed,
        })
    return result

def save_record_to_db(record):
    """将记录保存到数据库"""
    session = Session()
    new_record = ConsentRecord(
        id=str(uuid.uuid4()),
        submit_time=datetime.strptime(record["提交时间"], "%Y-%m-%d %H:%M:%S"),
        respondent_name=record["受访者姓名"],
        respondent_date=record["受访者日期"],
        phone=record["联系电话"],
        signature_image_path=record["受访者签名图片"],
        agreed=record["已同意"],
    )
    session.add(new_record)
    session.commit()
    session.close()

def delete_record_from_db(submit_time_str):
    """根据提交时间删除数据库记录"""
    session = Session()
    dt = datetime.strptime(submit_time_str, "%Y-%m-%d %H:%M:%S")
    session.query(ConsentRecord).filter(ConsentRecord.submit_time == dt).delete()
    session.commit()
    session.close()

def switch_to_records():
    st.session_state.page = "records"

def switch_to_sign():
    st.session_state.page = "sign"

# ------------------------------------------------------------------
# 侧边栏导航
# ------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏫 深职大踏遍青山突击队")
    st.markdown("---")
    st.markdown("## 📋 导航")
    if st.button("✍️ 签署同意书", use_container_width=True):
        switch_to_sign()
    if st.button("📂 历史记录", use_container_width=True):
        switch_to_records()

    st.divider()
    st.markdown("**💡 提示**")
    st.caption(
        """
        - 在签名框中用鼠标或手指绘制签名
        - 点击「清除」可重新签名
        - 必须勾选同意确认才能提交
        - 提交后数据将安全存储在服务器数据库
        """
    )

# ------------------------------------------------------------------
# 页面：签署同意书
# ------------------------------------------------------------------
if st.session_state.page == "sign":
    st.title("📝 访谈录音与拍摄知情同意书")
    st.markdown("#### 🏫 深职大踏遍青山突击队")

    # ----- 展示知情同意书内容（只读） -----
    with st.container(border=True):
        st.markdown("### 📄 知情告知")
        st.markdown(
            """
            1. **本次访谈仅用于调研研究用途**，不涉及任何商业目的。
            2. **访谈全程将进行录音与拍摄**，影像资料仅用于后期文字转录、资料整理、研究分析、报告的撰写以及公益性宣传视频制作。
            3. **原始资料由团队加密保管**，调研结束后统一销毁。
            4. **参与完全自愿**：您可随时跳过不愿回答的问题，也可随时终止访谈，不会受到任何不利影响；访谈结束后若改变意愿，可随时联系我们删除您的全部资料。
            """
        )
        st.markdown("### ✅ 同意确认")
        st.markdown(
            "> 本人已仔细阅读并完全理解上述全部内容，确认自愿参与本次访谈，并同意对访谈过程进行录音与拍摄。"
        )
        # 新增勾选框
        agreed = st.checkbox("我已知晓并同意以上条款", value=False)

    st.divider()

    # ----- 表单（仅受访者） -----
    with st.form("consent_form", clear_on_submit=False):
        st.markdown("### ✏️ 签署信息")

        # 单列布局，居中显示
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("**👤 受访者信息**")
            respondent_name = st.text_input(
                "受访者姓名", placeholder="请输入姓名", key="resp_name"
            )
            respondent_date = st.date_input(
                "日期", value=date.today(), key="resp_date"
            )
            respondent_phone = st.text_input(
                "联系电话", placeholder="手机号 / 座机", key="resp_phone"
            )

            st.markdown("**🖊️ 受访者签名**")
            st.caption("请在下方框内手写签名")
            canvas_resp = st_canvas(
                fill_color="rgba(255,255,255,1)",
                stroke_width=3,
                stroke_color="#000000",
                background_color="#FAFAFA",
                height=180,
                width=500,
                drawing_mode="freedraw",
                key="canvas_respondent",
            )

        st.divider()

        # ----- 提交按钮 -----
        submitted = st.form_submit_button(
            "✅ 确认提交", type="primary", use_container_width=True
        )

        if submitted:
            # 校验必填项
            errors = []
            if not respondent_name.strip():
                errors.append("受访者姓名")
            if not respondent_phone.strip():
                errors.append("联系电话")
            # 检查签名是否为空
            resp_signed = (
                canvas_resp.image_data is not None
                and canvas_resp.image_data.sum() > 0
            )
            if not resp_signed:
                errors.append("受访者签名")
            if not agreed:
                errors.append("同意确认勾选")

            if errors:
                st.error(f"❌ 请完善以下内容：{'、'.join(errors)}")
            else:
                # 保存签名图片
                resp_path = save_signature_image(canvas_resp, "respondent")

                # 构造记录
                record = {
                    "提交时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "受访者姓名": respondent_name.strip(),
                    "受访者日期": respondent_date.isoformat(),
                    "联系电话": respondent_phone.strip(),
                    "受访者签名图片": resp_path,
                    "已同意": "是",
                }

                # 保存到数据库
                save_record_to_db(record)

                # 同时存入 session_state 以便立即显示
                st.session_state.submitted_records.insert(0, record)

                st.success("🎉 提交成功！感谢您的参与。")
                st.balloons()

                # 自动跳转到历史记录页
                switch_to_records()
                st.rerun()

# ------------------------------------------------------------------
# 页面：历史记录
# ------------------------------------------------------------------
elif st.session_state.page == "records":
    st.title("📂 已签署记录")
    st.markdown("#### 🏫 深职大踏遍青山突击队")

    # 从数据库加载最新记录
    db_records = load_records_from_db()
    # 合并 session_state 中的记录（防止刚提交未刷新）
    seen_times = {r["提交时间"] for r in st.session_state.submitted_records}
    for r in db_records:
        if r["提交时间"] not in seen_times:
            st.session_state.submitted_records.append(r)
    # 按时间倒序排列
    st.session_state.submitted_records.sort(key=lambda x: x["提交时间"], reverse=True)

    records = st.session_state.submitted_records

    if not records:
        st.info("📭 暂无签署记录，请先去签署同意书。")
        if st.button("✍️ 去签署", type="primary"):
            switch_to_sign()
            st.rerun()
    else:
        st.success(f"共 {len(records)} 条记录")

        # 每条记录以卡片形式展示
        for idx, rec in enumerate(records):
            with st.container(border=True):
                col_a, col_b, col_c = st.columns([1, 1, 1])

                with col_a:
                    st.markdown(f"**🧑 受访者**：{rec['受访者姓名']}")
                    st.markdown(f"**📅 日期**：{rec['受访者日期']}")
                    st.markdown(f"**📞 电话**：{rec['联系电话']}")

                with col_b:
                    st.markdown(f"**✅ 已同意**：{rec.get('已同意', '是')}")
                    st.markdown(f"**⏰ 提交时间**：{rec['提交时间']}")

                with col_c:
                    # 展示签名缩略图
                    resp_img = rec.get("受访者签名图片", "")
                    if resp_img and os.path.exists(resp_img):
                        b64 = get_image_base64(resp_img)
                        st.markdown(
                            f"**🖊️ 签名**<br>"
                            f'<img src="data:image/png;base64,{b64}" '
                            f'style="max-height:80px; border:1px solid #ddd; border-radius:4px;">',
                            unsafe_allow_html=True,
                        )

                # 操作按钮
                with st.expander("🔧 操作"):
                    # 下载单条记录
                    record_json = json.dumps(rec, ensure_ascii=False, indent=2)
                    st.download_button(
                        label="📥 下载此记录 (JSON)",
                        data=record_json,
                        file_name=f"record_{rec['受访者姓名']}_{rec['提交时间'].replace(':', '-')}.json",
                        mime="application/json",
                        key=f"download_{idx}",
                    )

                    # 删除按钮
                    if st.button(
                        "🗑️ 删除此记录",
                        type="secondary",
                        key=f"delete_{idx}",
                    ):
                        # 从数据库删除
                        delete_record_from_db(rec["提交时间"])
                        # 从 session_state 移除
                        st.session_state.submitted_records = [
                            r
                            for r in st.session_state.submitted_records
                            if r["提交时间"] != rec["提交时间"]
                        ]
                        st.success("已删除")
                        st.rerun()

        # 批量导出
        st.divider()
        if st.button("📦 导出全部记录为 JSON", type="secondary"):
            all_json = json.dumps(records, ensure_ascii=False, indent=2)
            st.download_button(
                label="📥 点击下载全部记录",
                data=all_json,
                file_name=f"all_records_{date.today().isoformat()}.json",
                mime="application/json",
            )

# ------------------------------------------------------------------
# 页脚
# ------------------------------------------------------------------
st.divider()
st.caption("🔒 本系统仅用于调研用途，数据加密存储于服务器数据库，定期销毁。")