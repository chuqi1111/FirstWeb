"""
Admin panel - Shengye Hardware Store.
All code in English, UI in Chinese.
Top-right button to return to Client side.
Search + Category filter + Chinese file upload + Mobile responsive.
Run: streamlit run admin_app.py --server.port 8502
"""
import os
import sys
import json
from datetime import datetime
from PIL import Image
import streamlit as st
from sqlalchemy import func

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import (
    get_session, Product, Order, WantedItem, ShopConfig,
    IMAGE_DIR, QR_DIR
)

st.set_page_config(page_title="生业（和安）五金 - 管理后台", page_icon="A", layout="wide")

# ==================== Global CSS ====================
st.markdown("""
<style>
/* 手机兼容 */
@media (max-width: 768px) {
    [data-testid="column"] { flex: 1 1 100% !important; min-width: 100% !important; }
    .stColumns { flex-direction: column; }
}
/* 隐藏上传控件英文占位文字 */
[data-testid="stFileUploaderDropzone"] > div:first-child { display: none !important; }
[data-testid="stFileUploaderDropzone"] small { display: none !important; }
[data-testid="stFileUploaderDropzone"] button { margin: 0 auto; display: block; }
[data-testid="stFileUploaderDropzone"] {
    text-align: center; padding: 1rem; border: 2px dashed #ddd; border-radius: 8px;
}
</style>
""", unsafe_allow_html=True)

# ==================== Helpers ====================
def _fetch_products(search="", category="全部"):
    sess = get_session()
    q = sess.query(Product)
    if category != "全部": q = q.filter(Product.category == category)
    if search:
        like = f"%{search}%"
        q = q.filter((Product.name.like(like)) | (Product.description.like(like)))
    prods = q.order_by(Product.created_at.desc()).all(); sess.close(); return prods

def _fetch_product(pid):
    sess = get_session(); p = sess.query(Product).filter(Product.id == pid).first(); sess.close(); return p

def _fetch_orders():
    sess = get_session(); os_ = sess.query(Order).order_by(Order.created_at.desc()).all(); sess.close(); return os_

def _fetch_wanted():
    sess = get_session(); ws = sess.query(WantedItem).order_by(WantedItem.created_at.desc()).all(); sess.close(); return ws

def _fetch_config():
    sess = get_session(); c = sess.query(ShopConfig).first(); sess.close(); return c

def _save_image(f, prefix="product"):
    if f is None: return ""
    img = Image.open(f)
    p = os.path.join(IMAGE_DIR, f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.png")
    img.save(p); return p

def _upsert_product(name, cat, desc, price, img_path, stock, pid=None):
    sess = get_session()
    if pid:
        p = sess.query(Product).filter(Product.id == pid).first()
        if p: p.name, p.category, p.description = name, cat, desc
        p.price, p.image_path, p.stock = price, img_path, stock
    else:
        sess.add(Product(name=name, category=cat, description=desc, price=price, image_path=img_path, stock=stock))
    sess.commit(); sess.close()

def _delete_product(pid):
    sess = get_session()
    p = sess.query(Product).filter(Product.id == pid).first()
    if p:
        if p.image_path and os.path.exists(p.image_path): os.remove(p.image_path)
        sess.delete(p); sess.commit()
    sess.close()

def _toggle_active(pid):
    sess = get_session()
    p = sess.query(Product).filter(Product.id == pid).first()
    if p: p.active = not p.active; sess.commit()
    sess.close()

def _update_price(pid, np_):
    sess = get_session()
    p = sess.query(Product).filter(Product.id == pid).first()
    if p: p.price = float(np_); sess.commit()
    sess.close()

def _set_order_status(oid, s):
    sess = get_session()
    o = sess.query(Order).filter(Order.id == oid).first()
    if o: o.status = s; sess.commit()
    sess.close()

def _del_order(oid):
    sess = get_session()
    o = sess.query(Order).filter(Order.id == oid).first()
    if o: sess.delete(o); sess.commit()
    sess.close()

def _set_wanted_status(wid, s):
    sess = get_session()
    w = sess.query(WantedItem).filter(WantedItem.id == wid).first()
    if w: w.status = s; sess.commit()
    sess.close()

def _save_cfg(name, addr, wechat, phone, qr):
    sess = get_session()
    c = sess.query(ShopConfig).first()
    if not c:
        sess.add(ShopConfig(shop_name=name, address=addr, contact_wechat=wechat, contact_phone=phone, wechat_pay_qr=qr))
    else:
        c.shop_name, c.address = name, addr
        c.contact_wechat, c.contact_phone, c.wechat_pay_qr = wechat, phone, qr
    sess.commit(); sess.close()

# ==================== 右上角：返回用户端 ====================
tl, tr = st.columns([5, 1])
with tl:
    st.title("⚙️ 管理后台")
    st.caption("生业（和安）五金 · 广州市花都区狮岭镇皮革城")
with tr:
    st.markdown("<div style='height:0.8rem'></div>", unsafe_allow_html=True)
    if st.button("← 返回用户端", use_container_width=True, key="btn_back_client"):
        st.markdown('<meta http-equiv="refresh" content="0; url=http://localhost:8501">',
                    unsafe_allow_html=True)
        st.info("正在跳转到用户端...")

st.divider()

# ==================== 搜索 + 分类 ====================
sc1, sc2 = st.columns([2, 1])
with sc1:
    admin_search = st.text_input("🔍 搜索商品", placeholder="按名称或描述搜索...", key="admin_search")
with sc2:
    sess_tmp = get_session()
    cats = [r[0] for r in sess_tmp.query(Product.category).distinct().all() if r[0]]
    sess_tmp.close()
    admin_cat = st.selectbox("分类筛选", ["全部"] + cats, key="admin_cat")

st.divider()

# ==================== Tabs ====================
tab_p, tab_o, tab_w, tab_s = st.tabs(["商品管理", "订单管理", "求购信息", "店铺设置"])

# ===== 商品管理 =====
with tab_p:
    st.markdown("### 商品管理")
    with st.expander("➕ 上架新商品", expanded=False):
        with st.form("add_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                pname = st.text_input("商品名称 *", placeholder="如：不锈钢内六角螺丝M8x60")
                pcat = st.text_input("分类", value="螺丝", placeholder="螺丝/扳手/钳子/电钻")
                pprice = st.number_input("售价(元) *", min_value=0.01, value=5.0, step=0.5)
            with c2:
                pstock = st.number_input("库存数量", min_value=0, value=100, step=1)
                pdesc = st.text_area("规格描述", placeholder="如：304不锈钢 | 长度60mm | 一盒100个", height=100)
                st.markdown("#### 商品图片")
                st.caption("点击下方按钮上传图片，支持 PNG / JPG / JPEG 格式")
                pimg = st.file_uploader("", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
            if st.form_submit_button("上架商品", type="primary", use_container_width=True):
                if not pname.strip(): st.error("商品名称必填")
                elif pprice <= 0: st.error("价格必须大于0")
                else:
                    ip = _save_image(pimg, "product") if pimg else ""
                    _upsert_product(pname.strip(), pcat.strip() or "其他", pdesc.strip(), float(pprice), ip, int(pstock))
                    st.success(f"「{pname}」上架成功！"); st.rerun()

    st.divider()
    products = _fetch_products(admin_search, admin_cat)
    if not products: st.info("暂无商品")
    else:
        st.caption(f"共 {len(products)} 件商品")
        for p in products:
            with st.container(border=True):
                r1, r2, r3, r4 = st.columns([1, 3, 1, 1])
                with r1:
                    if p.image_path and os.path.exists(p.image_path): st.image(p.image_path, width=80)
                    else: st.markdown("📦")
                with r2:
                    st.markdown(f"**{p.name}**")
                    st.caption(f"分类:{p.category} | 库存:{p.stock} | {p.created_at.strftime('%m-%d')}")
                    if p.description: st.caption(p.description[:100])
                with r3:
                    st.markdown(f"## ¥{p.price:.2f}")
                    st.caption("在售中" if p.active else "已下架")
                with r4:
                    if p.active:
                        if st.button("下架", key=f"da_{p.id}"): _toggle_active(p.id); st.rerun()
                    else:
                        if st.button("上架", key=f"aa_{p.id}"): _toggle_active(p.id); st.rerun()
                    if st.button("删除", key=f"dp_{p.id}"): _delete_product(p.id); st.rerun()
                    np2 = st.number_input("改价", min_value=0.01, value=float(p.price),
                                           key=f"np_{p.id}", label_visibility="collapsed", step=0.5)
                    if st.button("更新价", key=f"up_{p.id}"): _update_price(p.id, np2); st.success("已更新"); st.rerun()

    st.divider()
    with st.expander("✏️ 编辑已有商品"):
        all_p = _fetch_products()
        if all_p:
            sel = st.selectbox("选择商品", [(p.id, p.name) for p in all_p], format_func=lambda x: x[1])
            if sel:
                pd = _fetch_product(sel[0])
                if pd:
                    with st.form(f"edit_{pd.id}"):
                        en = st.text_input("名称", value=pd.name)
                        ec = st.text_input("分类", value=pd.category)
                        ep = st.number_input("价格", min_value=0.01, value=float(pd.price), step=0.5)
                        es = st.number_input("库存", min_value=0, value=pd.stock, step=1)
                        ed = st.text_area("描述", value=pd.description or "", height=80)
                        st.markdown("#### 更换图片(选填)")
                        st.caption("点击下方按钮上传新图片，支持 PNG / JPG / JPEG 格式")
                        ei = st.file_uploader("", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
                        if st.form_submit_button("保存修改", type="primary"):
                            nip = pd.image_path
                            if ei is not None: nip = _save_image(ei, "product")
                            _upsert_product(en.strip(), ec.strip(), ed.strip(), float(ep), nip, int(es), pid=pd.id)
                            st.success("已保存"); st.rerun()
        else: st.info("暂无商品")

# ===== 订单管理 =====
with tab_o:
    st.markdown("### 订单管理")
    orders = _fetch_orders()
    if not orders: st.info("暂无订单")
    else:
        st.caption(f"共 {len(orders)} 笔订单")
        for o in orders:
            with st.container(border=True):
                oc1, oc2, oc3 = st.columns([2, 2, 1])
                with oc1:
                    st.markdown(f"**订单号：** `{o.order_no}`")
                    st.caption(o.created_at.strftime("%Y-%m-%d %H:%M:%S"))
                    st.markdown(f"**{o.customer_name}** | {o.customer_phone}")
                    if o.customer_wechat: st.caption(f"微信: {o.customer_wechat}")
                with oc2:
                    try:
                        items = json.loads(o.items_json)
                        for pid, item in items.items():
                            st.markdown(f"- {item['name']} x {item['quantity']} = ¥{item['price']*item['quantity']:.2f}")
                    except: st.caption("(订单明细解析失败)")
                    st.markdown(f"### 合计：¥{o.total_amount:.2f}")
                    if o.remark: st.caption(f"备注: {o.remark}")
                with oc3:
                    st.markdown(f"**状态：{o.status}**")
                    ns = st.selectbox("更新", ["待付款", "已付款", "已完成", "已取消"],
                                      index=["待付款", "已付款", "已完成", "已取消"].index(o.status),
                                      key=f"os_{o.id}", label_visibility="collapsed")
                    if ns != o.status: _set_order_status(o.id, ns); st.rerun()
                    if st.button("删除", key=f"do_{o.id}"): _del_order(o.id); st.rerun()

# ===== 求购信息 =====
with tab_w:
    st.markdown("### 用户求购信息")
    wants = _fetch_wanted()
    if not wants: st.info("暂无求购")
    else:
        for w in wants:
            with st.container(border=True):
                wc1, wc2, wc3 = st.columns([2, 2, 1])
                with wc1:
                    st.markdown("**求购内容**"); st.write(w.description)
                    st.caption(w.created_at.strftime("%Y-%m-%d %H:%M:%S"))
                    st.caption(f"理想价格：{w.ideal_price} | 联系：{w.contact}")
                with wc2:
                    if w.image_path and os.path.exists(w.image_path): st.image(w.image_path, width=150)
                with wc3:
                    st.markdown(f"**{w.status}**")
                    nws = st.selectbox("更新", ["待处理", "已联系", "已完成"],
                                       index=["待处理", "已联系", "已完成"].index(w.status),
                                       key=f"ws_{w.id}", label_visibility="collapsed")
                    if nws != w.status: _set_wanted_status(w.id, nws); st.rerun()

# ===== 店铺设置 =====
with tab_s:
    st.markdown("### 店铺设置")
    cfg = _fetch_config()
    with st.form("cfg_form"):
        st.markdown("#### 基本信息")
        sname = st.text_input("店铺名称", value=cfg.shop_name if cfg else "生业（和安）五金")
        saddr = st.text_input("店铺地址", value=cfg.address if cfg else "广州市花都区狮岭镇皮革城")
        st.markdown("#### 客服联系方式")
        swechat = st.text_input("客服微信号", value=cfg.contact_wechat if cfg else "")
        sphone = st.text_input("客服电话", value=cfg.contact_phone if cfg else "")
        st.markdown("#### 微信收款码")
        st.caption("上传微信「收付款 → 二维码收款 → 保存图片」得到的二维码")
        if cfg and cfg.wechat_pay_qr and os.path.exists(cfg.wechat_pay_qr):
            st.image(cfg.wechat_pay_qr, width=200); st.caption("✅ 当前已设置收款码")
        else:
            st.caption("⚠️ 尚未设置收款码")
        st.markdown("#### 上传/更换收款码")
        st.caption("点击下方按钮上传图片，支持 PNG / JPG / JPEG 格式")
        sqr = st.file_uploader("", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
        if st.form_submit_button("保存设置", type="primary"):
            qp = cfg.wechat_pay_qr if cfg else ""
            if sqr is not None: qp = _save_image(sqr, "wechat_qr")
            _save_cfg(sname.strip(), saddr.strip(), swechat.strip(), sphone.strip(), qp)
            st.success("已保存！"); st.rerun()

    st.divider()
    st.markdown("#### 数据概览")
    sess = get_session()
    n_p = sess.query(Product).count()
    n_pa = sess.query(Product).filter(Product.active == True).count()
    n_o = sess.query(Order).count()
    n_op = sess.query(Order).filter(Order.status == "待付款").count()
    n_oy = sess.query(Order).filter(Order.status == "已付款").count()
    n_od = sess.query(Order).filter(Order.status == "已完成").count()
    n_w = sess.query(WantedItem).count()
    rev = sess.query(func.sum(Order.total_amount)).filter(Order.status.in_(["已付款", "已完成"])).scalar() or 0
    sess.close()

    d1, d2, d3, d4, d5, d6, d7 = st.columns(7)
    d1.metric("商品", n_p, f"在售 {n_pa}")
    d2.metric("订单", n_o)
    d3.metric("待付款", n_op)
    d4.metric("已付款", n_oy)
    d5.metric("已完成", n_od)
    d6.metric("求购", n_w)
    d7.metric("营业额", f"¥{rev:.2f}")

    st.divider()
    with st.expander("⚠️ 危险操作"):
        st.warning("以下操作不可恢复！")
        dc1, dc2 = st.columns(2)
        with dc1:
            if st.button("清空所有订单"):
                sess = get_session(); sess.query(Order).delete(); sess.commit(); sess.close()
                st.success("已清空"); st.rerun()
        with dc2:
            if st.button("清空所有求购"):
                sess = get_session(); sess.query(WantedItem).delete(); sess.commit(); sess.close()
                st.success("已清空"); st.rerun()
