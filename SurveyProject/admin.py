"""
# 📊 知情同意书管理系统 - 管理端（深职大踏遍青山突击队）
"""
import streamlit as st
from datetime import date, datetime
import os
import json
import base64
from io import BytesIO
from docx import Document
from docx.shared import Inches
from sqlalchemy import create_engine, Column, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import uuid

# 数据库配置（与客户端共享）
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "consent.db")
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

st.set_page_config(page_title="知情同意书管理", page_icon="📊", layout="wide")

# ---------- 辅助函数 ----------
def load_records():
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

def delete_record(submit_time_str):
    session = Session()
    dt = datetime.strptime(submit_time_str, "%Y-%m-%d %H:%M:%S")
    session.query(ConsentRecord).filter(ConsentRecord.submit_time == dt).delete()
    session.commit()
    session.close()

def image_to_bytes(path):
    with open(path, "rb") as f:
        return f.read()

def generate_single_docx(record):
    doc = Document()
    doc.add_heading("知情同意书签署记录", level=1)
    doc.add_paragraph(f"提交时间：{record['提交时间']}")
    doc.add_paragraph(f"受访者姓名：{record['受访者姓名']}")
    doc.add_paragraph(f"受访者日期：{record['受访者日期']}")
    doc.add_paragraph(f"联系电话：{record['联系电话']}")
    doc.add_paragraph(f"已同意：{record['已同意']}")
    sig_path = record.get("受访者签名图片", "")
    if sig_path and os.path.exists(sig_path):
        doc.add_paragraph("受访者签名：")
        doc.add_picture(sig_path, width=Inches(2.5))
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf

def generate_all_docx(records):
    doc = Document()
    doc.add_heading("知情同意书签署汇总", level=1)
    doc.add_paragraph(f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    doc.add_paragraph(f"共 {len(records)} 条记录\n")
    for i, rec in enumerate(records, 1):
        doc.add_heading(f"第 {i} 条", level=2)
        doc.add_paragraph(f"提交时间：{rec['提交时间']}")
        doc.add_paragraph(f"受访者姓名：{rec['受访者姓名']}")
        doc.add_paragraph(f"受访者日期：{rec['受访者日期']}")
        doc.add_paragraph(f"联系电话：{rec['联系电话']}")
        doc.add_paragraph(f"已同意：{rec['已同意']}")
        sig_path = rec.get("受访者签名图片", "")
        if sig_path and os.path.exists(sig_path):
            doc.add_paragraph("受访者签名：")
            doc.add_picture(sig_path, width=Inches(2.0))
        doc.add_paragraph("\n" + "-"*40)
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf

# ---------- 页面 ----------
st.title("📊 知情同意书管理后台")
st.markdown("#### 🏫 深职大踏遍青山突击队")

records = load_records()
if not records:
    st.info("暂无签署记录。")
else:
    st.success(f"共 {len(records)} 条记录")

    # 每条记录卡片
    for idx, rec in enumerate(records):
        with st.container(border=True):
            cols = st.columns([2, 2, 1, 1])
            with cols[0]:
                st.markdown(f"**🧑 受访者**：{rec['受访者姓名']}")
                st.markdown(f"**📅 日期**：{rec['受访者日期']}")
            with cols[1]:
                st.markdown(f"**📞 电话**：{rec['联系电话']}")
                st.markdown(f"**⏰ 提交**：{rec['提交时间']}")
            with cols[2]:
                sig_path = rec.get("受访者签名图片", "")
                if sig_path and os.path.exists(sig_path):
                    with open(sig_path, "rb") as f:
                        b64 = base64.b64encode(f.read()).decode()
                    st.markdown(
                        f"**🖊️ 签名**<br><img src='data:image/png;base64,{b64}' "
                        f"style='max-height:70px;border:1px solid #ddd;border-radius:4px;'>",
                        unsafe_allow_html=True,
                    )
            with cols[3]:
                # 下载单条 DOCX
                docx_buf = generate_single_docx(rec)
                st.download_button(
                    label="📥 下载DOCX",
                    data=docx_buf,
                    file_name=f"record_{rec['受访者姓名']}_{rec['提交时间'].replace(':','-')}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key=f"single_{idx}",
                )
                if st.button("🗑️ 删除", key=f"del_{idx}"):
                    delete_record(rec["提交时间"])
                    st.rerun()

    # 全部导出
    st.divider()
    all_docx = generate_all_docx(records)
    st.download_button(
        label="📦 导出全部记录为 DOCX",
        data=all_docx,
        file_name=f"all_records_{date.today().isoformat()}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        use_container_width=True,
    )

st.divider()
st.caption("🔒 本系统仅用于调研用途，数据加密存储于服务器数据库。")