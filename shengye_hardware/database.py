"""
Shared database module for Shengye Hardware Store.
Both client_app and admin_app import from here only.
"""
import os
import uuid
from datetime import datetime

from sqlalchemy import create_engine, Column, String, Text, Float, Integer, DateTime, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base

# ---- Auto-detect writable data directory ----
def _get_data_dir():
    candidates = [
        os.environ.get("SHENGYE_DATA_DIR", ""),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"),
        os.path.join(os.getcwd(), "data"),
        os.path.join(os.path.expanduser("~"), "shengye_data"),
        "/tmp/shengye_data",
    ]
    for c in candidates:
        if not c:
            continue
        try:
            os.makedirs(c, exist_ok=True)
            test_file = os.path.join(c, "_write_test.tmp")
            with open(test_file, "w") as f:
                f.write("ok")
            os.remove(test_file)
            return c
        except Exception:
            continue
    return os.path.join(os.getcwd(), "data")

DATA_DIR = _get_data_dir()
os.makedirs(DATA_DIR, exist_ok=True)
IMAGE_DIR = os.path.join(DATA_DIR, "images")
QR_DIR = os.path.join(DATA_DIR, "qrcodes")
os.makedirs(IMAGE_DIR, exist_ok=True)
os.makedirs(QR_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "hardware.db")
engine = create_engine("sqlite:///" + DB_PATH, echo=False)
Base = declarative_base()

# ---- Models ----
class Product(Base):
    __tablename__ = "products"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(200), nullable=False)
    category = Column(String(50), default="其他")
    description = Column(Text)
    price = Column(Float, nullable=False)
    image_path = Column(String(300))
    stock = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    active = Column(Boolean, default=True)

class Order(Base):
    __tablename__ = "orders"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_no = Column(String(50), unique=True)
    items_json = Column(Text)
    total_amount = Column(Float)
    customer_name = Column(String(100))
    customer_phone = Column(String(50))
    customer_wechat = Column(String(100))
    remark = Column(Text)
    status = Column(String(20), default="待付款")
    created_at = Column(DateTime, default=datetime.utcnow)

class WantedItem(Base):
    __tablename__ = "wanted_items"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    description = Column(Text, nullable=False)
    image_path = Column(String(300))
    contact = Column(String(200))
    ideal_price = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="待处理")

class ShopConfig(Base):
    __tablename__ = "shop_config"
    id = Column(Integer, primary_key=True)
    shop_name = Column(String(200), default="生业（和安）五金")
    address = Column(String(300), default="广州市花都区狮岭镇皮革城")
    wechat_pay_qr = Column(String(300))
    contact_wechat = Column(String(100))
    contact_phone = Column(String(50))

Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

def get_session():
    return SessionLocal()

def generate_order_no():
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    return "SY" + ts + uuid.uuid4().hex[:4].upper()
