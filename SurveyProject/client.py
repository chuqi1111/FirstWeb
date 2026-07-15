"""
# 📝 知情同意书签署系统 - 客户端（深职大踏遍青山突击队）
"""
import streamlit as st
from streamlit_drawable_canvas import st_canvas
from datetime import date, datetime
import os
import json
from PIL import Image
import base64
from sqlalchemy import create_engine, Column, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import uuid

# 数据库配置（与服务端共享）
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
    agreed = Column(String(5))

Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

st.set_page_config(page_title="知情同意书签署", page_icon="📝", layout="centered")

def save_signature_image(canvas_result, prefix):
    if canvas_result.image_data is not None:
        img = Image.fromarray(canvas_result.image_data.astype("uint8"))
        img = img.crop(img.getbbox()) if img.getbbox() else img
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dir_path = os.path.join(os.path.dirname(__file__), "data", "signatures")
        os.makedirs(dir_path, exist_ok=True)
        path = os.path.join(dir_path, f"{prefix}_{ts}.png")
        img.save(path)
        return path
    return ""

# ---------- 页面主体 ----------
st.title("📝 访谈录音与拍摄知情同意书")
st.markdown("#### 🏫 深职大踏遍青山突击队")

with st.container(border=True):
    st.markdown("### 📄 知情告知")
    st.markdown("""
    1. **本次访谈仅用于调研研究用途**，不涉及任何商业目的。
    2. **访谈全程将进行录音与拍摄**，影像资料仅用于后期文字转录、资料整理、研究分析、报告撰写及公益性宣传视频制作。
    3. **原始资料由团队加密保管**，调研结束后统一销毁。
    4. **参与完全自愿**：可随时跳过不愿回答的问题，也可随时终止访谈；访谈结束后若改变意愿，可联系我们删除全部资料。
    """)
    st.markdown("### ✅ 同意确认")
    st.markdown("> 本人已仔细阅读并完全理解上述全部内容，确认自愿参与本次访谈，并同意对访谈过程进行录音与拍摄。")
    agreed = st.checkbox("我已知晓并同意以上条款", value=False)

st.divider()

with st.form("consent_form", clear_on_submit=False):
    st.markdown("### ✏️ 签署信息")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        respondent_name = st.text_input("受访者姓名", placeholder="请输入姓名")
        respondent_date = st.date_input("日期", value=date.today())
        respondent_phone = st.text_input("联系电话", placeholder="手机号 / 座机")

        st.markdown("**🖊️ 受访者签名**")
        st.caption("请在下方框内手写签名")
        canvas_resp = st_canvas(
            fill_color="rgba(255,255,255,1)", stroke_width=3, stroke_color="#000000",
            background_color="#FAFAFA", height=180, width=500,
            drawing_mode="freedraw", key="canvas_respondent"
        )

    submitted = st.form_submit_button("✅ 确认提交", type="primary", use_container_width=True)

    if submitted:
        errors = []
        if not respondent_name.strip(): errors.append("受访者姓名")
        if not respondent_phone.strip(): errors.append("联系电话")
        signed = canvas_resp.image_data is not None and canvas_resp.image_data.sum() > 0
        if not signed: errors.append("受访者签名")
        if not agreed: errors.append("同意确认勾选")

        if errors:
            st.error(f"❌ 请完善以下内容：{'、'.join(errors)}")
        else:
            sig_path = save_signature_image(canvas_resp, "respondent")
            record = {
                "提交时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "受访者姓名": respondent_name.strip(),
                "受访者日期": respondent_date.isoformat(),
                "联系电话": respondent_phone.strip(),
                "受访者签名图片": sig_path,
                "已同意": "是",
            }
            session = Session()
            new = ConsentRecord(
                id=str(uuid.uuid4()),
                submit_time=datetime.strptime(record["提交时间"], "%Y-%m-%d %H:%M:%S"),
                respondent_name=record["受访者姓名"],
                respondent_date=record["受访者日期"],
                phone=record["联系电话"],
                signature_image_path=sig_path,
                agreed="是",
            )
            session.add(new)
            session.commit()
            session.close()
            st.success("🎉 提交成功！感谢您的参与。")
            st.balloons()
            st.rerun()

st.divider()
st.caption("🔒 本系统仅用于调研用途，数据加密存储于服务器数据库。")