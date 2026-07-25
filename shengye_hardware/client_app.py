"""
Client side - Shengye Hardware Store.
All code in English, UI in Chinese.
Top-right button to switch to Admin side.
Search + Category filter + Chinese file upload + Mobile responsive.
Run: streamlit run client_app.py --server.port 8501
"""
import os
import sys
import json
from datetime import datetime
from PIL import Image
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import (
    get_session, Product, Order, WantedItem, ShopConfig,
    generate_order_no, IMAGE_DIR, QR_DIR
)

st.set_page_config(page_title="生业（和安）五金 - 选购", page_icon="H", layout="wide")

# ==================== Global CSS ====================
st.markdown("""
<style>
/* 手机兼容：窄屏下列堆叠 */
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

# ==================== Session state ====================
def _init_session():
    defaults = {
        "cart": {}, "current_page": "browse",
        "current_order_no": "", "current_order_total": 0,
        "category_filter": "全部", "search_keyword": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
_init_session()

# ==================== Helpers ====================
def _load_config():
    sess = get_session(); c = sess.query(ShopConfig).first(); sess.close(); return c

def _load_products(search="", category="全部"):
    sess = get_session()
    q = sess.query(Product).filter(Product.active == True)
    if category != "全部": q = q.filter(Product.category == category)
    if search:
        like = f"%{search}%"
        q = q.filter((Product.name.like(like)) | (Product.description.like(like)))
    return q.order_by(Product.created_at.desc()).all()

def _load_categories():
    sess = get_session()
    cats = [r[0] for r in sess.query(Product.category).distinct().all() if r[0]]
    sess.close(); return cats

def _add_to_cart(pid, name, price):
    cart = st.session_state.cart
    if pid in cart: cart[pid]["quantity"] += 1
    else: cart[pid] = {"name": name, "price": float(price), "quantity": 1}
    st.session_state.cart = cart

def _remove_from_cart(pid):
    if pid in st.session_state.cart: del st.session_state.cart[pid]

def _update_qty(pid, qty):
    cart = st.session_state.cart
    if pid in cart:
        if qty <= 0: del cart[pid]
        else: cart[pid]["quantity"] = qty
    st.session_state.cart = cart

def _calc_total():
    return sum(v["price"] * v["quantity"] for v in st.session_state.cart.values())

def _go(page):
    st.session_state.current_page = page; st.rerun()

def _save_wanted(desc, img_file, price, wechat, phone):
    img_path = ""
    if img_file is not None:
        img = Image.open(img_file)
        img_path = os.path.join(IMAGE_DIR, f"wanted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        img.save(img_path)
    parts = []
    if wechat.strip(): parts.append(f"微信:{wechat.strip()}")
    if phone.strip(): parts.append(f"电话:{phone.strip()}")
    sess = get_session()
    sess.add(WantedItem(description=desc.strip(), image_path=img_path,
                        contact=" / ".join(parts), ideal_price=price.strip() or "未填写"))
    sess.commit(); sess.close()

def _place_order(name, phone, wechat, remark):
    total = _calc_total(); order_no = generate_order_no()
    sess = get_session()
    sess.add(Order(order_no=order_no, items_json=json.dumps(st.session_state.cart, ensure_ascii=False),
                  total_amount=total, customer_name=name.strip(),
                  customer_phone=phone.strip(), customer_wechat=wechat.strip(),
                  remark=remark.strip(), status="待付款"))
    sess.commit(); sess.close()
    st.session_state.cart = {}
    return order_no, total

def _mark_paid(order_no):
    sess = get_session()
    o = sess.query(Order).filter(Order.order_no == order_no).first()
    if o: o.status = "已付款"; sess.commit()
    sess.close()

# ==================== Load config ====================
_cfg = _load_config()
shop_name = _cfg.shop_name if _cfg else "生业（和安）五金"
shop_addr = _cfg.address if _cfg else "广州市花都区狮岭镇皮革城"
shop_wechat = _cfg.contact_wechat if _cfg else ""
shop_phone = _cfg.contact_phone if _cfg else ""
qr_path = None
if _cfg and _cfg.wechat_pay_qr and os.path.exists(_cfg.wechat_pay_qr): qr_path = _cfg.wechat_pay_qr
else:
    fb = os.path.join(QR_DIR, "wechat_pay.png")
    if os.path.exists(fb): qr_path = fb

# ==================== 右上角：切换到管理端 ====================
tl, tr = st.columns([5, 1])
with tl:
    st.title(shop_name); st.caption(shop_addr)
with tr:
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    if st.button("⚙️ 管理端", use_container_width=True, key="btn_goto_admin"):
        st.markdown('<meta http-equiv="refresh" content="0; url=http://localhost:8502">',
                    unsafe_allow_html=True)
        st.info("正在跳转到管理端...")

st.divider()

# ==================== Page routing ====================
page = st.session_state.current_page

# ========== 商品浏览 ==========
if page == "browse":
    # 搜索 + 分类
    sc1, sc2 = st.columns([2, 1])
    with sc1:
        kw = st.text_input("🔍 搜索商品", value=st.session_state.search_keyword,
                           placeholder="输入商品名称或关键词...", label_visibility="collapsed")
        if kw != st.session_state.search_keyword:
            st.session_state.search_keyword = kw; st.rerun()
    with sc2:
        cats = _load_categories(); all_cats = ["全部"] + cats
        if st.session_state.category_filter not in all_cats: st.session_state.category_filter = "全部"
        sel = st.selectbox("分类", all_cats, index=all_cats.index(st.session_state.category_filter),
                           label_visibility="collapsed")
        if sel != st.session_state.category_filter:
            st.session_state.category_filter = sel; st.rerun()

    st.divider()
    products = _load_products(st.session_state.search_keyword, st.session_state.category_filter)
    if not products:
        st.info("没有找到符合条件的商品，换个关键词试试～")
    else:
        cols = st.columns(3)
        for i, prod in enumerate(products):
            with cols[i % 3]:
                with st.container(border=True):
                    if prod.image_path and os.path.exists(prod.image_path):
                        st.image(prod.image_path, use_container_width=True)
                    else:
                        st.markdown('<div style="height:120px;display:flex;align-items:center;'
                                    'justify-content:center;background:#f0f0f0;border-radius:8px;">'
                                    '<span style="font-size:48px;">📦</span></div>', unsafe_allow_html=True)
                    st.markdown(f"### {prod.name}")
                    st.caption(f"分类: {prod.category} | 库存: {prod.stock}")
                    if prod.description:
                        with st.expander("查看规格参数"): st.write(prod.description)
                    st.markdown(f"## ¥{prod.price:.2f}")

                    with st.expander("💬 价格不合适？告诉我您的心理价"):
                        ideal = st.number_input("理想价格(元)", min_value=0.0,
                                                value=round(prod.price*0.85, 2), step=0.5,
                                                key=f"ideal_{prod.id}")
                        fb_msg = st.text_area("补充说明(选填)", placeholder="如：量大能优惠吗？",
                                              key=f"fb_{prod.id}", height=60)
                        if st.button("提交价格反馈", key=f"fb_btn_{prod.id}"):
                            st.success(f"已记录！理想价 ¥{ideal:.2f}，老板会考虑。")

                    st.divider()
                    qc, bc = st.columns([1, 2])
                    with qc:
                        qty = st.number_input("数量", min_value=1, max_value=max(prod.stock, 1),
                                              value=1, key=f"qty_{prod.id}", label_visibility="collapsed")
                    with bc:
                        if st.button("加入购物车", key=f"add_{prod.id}", use_container_width=True):
                            _add_to_cart(prod.id, prod.name, prod.price); st.success("已加入购物车")

    st.divider()
    st.markdown("### 找不到想要的五金？")
    st.caption("上传图片 + 描述，老板收到后会主动联系您")
    if st.button("📢 发布求购信息", type="secondary", use_container_width=True): _go("wanted")

# ========== 购物车 ==========
elif page == "cart":
    st.header("🛒 我的购物车")
    cart = st.session_state.cart
    if not cart:
        st.info("购物车空空如也～ 快去挑几件五金吧！")
        if st.button("← 返回选购", use_container_width=True): _go("browse")
    else:
        total = 0
        for pid, item in list(cart.items()):
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                with c1: st.markdown(f"**{item['name']}**"); st.caption(f"单价 ¥{item['price']:.2f}")
                with c2:
                    nq = st.number_input("数量", min_value=1, value=item["quantity"],
                                         key=f"cq_{pid}", label_visibility="collapsed")
                    if nq != item["quantity"]: _update_qty(pid, nq); st.rerun()
                with c3:
                    sub = item["price"] * item["quantity"]; total += sub
                    st.markdown(f"**¥{sub:.2f}**")
                with c4:
                    if st.button("删除", key=f"cd_{pid}"): _remove_from_cart(pid); st.rerun()
        st.divider()
        st.markdown(f"## 合计：¥{total:.2f}")
        cb, cc = st.columns(2)
        with cb:
            if st.button("← 继续选购", use_container_width=True): _go("browse")
        with cc:
            if st.button("去结算 →", type="primary", use_container_width=True): _go("checkout")

# ========== 结算 ==========
elif page == "checkout":
    st.header("订单结算")
    if not st.session_state.cart:
        st.warning("购物车为空，无法结算")
        if st.button("← 返回选购"): _go("browse")
        st.stop()
    for pid, item in st.session_state.cart.items():
        st.markdown(f"- {item['name']} x {item['quantity']} = **¥{item['price']*item['quantity']:.2f}**")
    st.markdown(f"#### 总计：¥{_calc_total():.2f}")
    st.divider()
    st.markdown("#### 联系信息")
    with st.form("checkout_form"):
        name = st.text_input("姓名 *", placeholder="收货人姓名")
        phone = st.text_input("电话 *", placeholder="手机号")
        wechat = st.text_input("微信号(选填)")
        remark = st.text_area("备注(选填)", placeholder="如：送货上门时间、特殊要求等")
        if st.form_submit_button("提交订单", type="primary", use_container_width=True):
            if not name.strip() or not phone.strip(): st.error("请填写姓名和电话")
            else:
                order_no, total = _place_order(name, phone, wechat, remark)
                st.session_state.current_order_no = order_no
                st.session_state.current_order_total = total
                _go("pay")
    if st.button("← 返回购物车", use_container_width=True): _go("cart")

# ========== 支付 ==========
elif page == "pay":
    st.header("微信支付")
    order_no = st.session_state.current_order_no
    order_total = st.session_state.current_order_total
    if not order_no:
        st.warning("没有待支付订单")
        if st.button("← 返回选购"): _go("browse")
        st.stop()
    st.success(f"订单已提交！订单号：`{order_no}`")
    st.markdown(f"### 应付金额：¥{order_total:.2f}")
    st.divider()
    if qr_path:
        st.markdown("#### 请使用微信扫码付款")
        st.image(qr_path, width=300)
        st.info(f"付款时请在转账备注中填写订单号：{order_no}，方便老板核对")
    else:
        st.warning("商家暂未设置微信收款码")
        if shop_wechat: st.markdown(f"微信：{shop_wechat}")
        if shop_phone: st.markdown(f"电话：{shop_phone}")
    st.divider()
    cp1, cp2 = st.columns(2)
    with cp1:
        if st.button("✅ 我已完成付款", type="primary", use_container_width=True):
            _mark_paid(order_no); st.session_state.current_order_no = ""
            st.session_state.current_order_total = 0
            st.success("付款确认提交成功！老板会尽快核实。"); st.balloons()
    with cp2:
        if st.button("← 返回首页", use_container_width=True): _go("browse")

# ========== 求购 ==========
elif page == "wanted":
    st.header("发布求购信息")
    st.caption("找不到需要的五金？描述一下，留下联系方式，老板主动联系您")
    with st.form("wanted_form", clear_on_submit=True):
        st.markdown("#### 求购描述 *")
        desc = st.text_area("描述", placeholder="例如：304不锈钢内六角螺丝 M8x60mm，需要约50个",
                            height=120, label_visibility="collapsed")
        st.markdown("#### 参考图片(选填)")
        st.caption("点击下方按钮上传图片，支持 PNG / JPG / JPEG 格式")
        wimg = st.file_uploader("", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
        st.markdown("#### 理想价格(选填)")
        wprice = st.text_input("期望价格", placeholder="如：50元以内 / 按市场价走")
        st.markdown("#### 联系方式(至少填一项) *")
        wc1, wc2 = st.columns(2)
        with wc1: wwechat = st.text_input("微信号")
        with wc2: wphone = st.text_input("电话")
        if st.form_submit_button("提交求购", type="primary", use_container_width=True):
            if not desc.strip(): st.error("请填写求购描述")
            elif not wwechat.strip() and not wphone.strip():
                st.error("请至少填写一种联系方式（微信或电话）")
            else:
                _save_wanted(desc, wimg, wprice, wwechat, wphone)
                st.success("求购发布成功！老板看到后会尽快联系您。"); st.balloons()
    st.divider()
    if st.button("← 返回首页", use_container_width=True): _go("browse")

# ==================== Footer ====================
st.divider()
fc1, fc2 = st.columns(2)
with fc1: st.markdown(f"**{shop_name}**"); st.caption(shop_addr)
with fc2:
    if shop_wechat: st.caption(f"微信：{shop_wechat}")
    if shop_phone: st.caption(f"电话：{shop_phone}")
    st.caption("专业五金 · 诚信经营 · 童叟无欺")
