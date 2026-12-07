#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوت XO لتليجرام — نسخة بايثون (تحويل من كود PHP الأصلي) + نظام نقاط.

نفس السلوك والرسائل العربية: /start، بحث inline، كارت «العب XO»،
وبعدها ضغطات الأزرار بتعدّل نفس الرسالة لحد الفوز أو التعادل.

وكمان:
  • نقطة لكل فوز (POINTS_PER_WIN تحت) بتتحفظ في data/scores.json
  • توب ٤ لاعبين بأسمائهم في /start وفي أمر «توب»
  • إشعار للفايز بنقطه ورصيده وترتيبه
  • «نقاطي» في الخاص و«نقاطي اكس او» في الجروب (/points شغال في الاتنين)
  • ترحيب افتراضي فيه اسم المستخدم وزرار «ابدأ اللعب» يفتح البوت على طول
    (أي رسالة مش أمر ولا لعبة ولا «نقاطي» بيرد عليها البوت بالترحيب ده)
  • لوحة أدمن كاملة بـ /ad: إحصائيات، حظر وإلغاء حظر، خروج من المجموعات،
    إذاعة (بتثبيت أو عادي)، اشتراك إجباري، وأزرار المطور وقناة السورس
  • صورة/فيديو /start (xo.png أو xo.gif أو xo.mp4 جنب السكربت) فوق رسالة الترحيب
  • لوحة الأدمن: اكتب /ad من حساب الآيدي ADMIN_ID (تحت) — فيها الإحصائيات،
    الحظر وإلغاء الحظر، الخروج من المجموعات، الإذاعة، والاشتراك الإجباري

التشغيل:
    1) حط توكن البوت من @BotFather في BOT_TOKEN تحت
    2) python xo_bot.py
    من @BotFather: /setinline عشان زرار «تحدي اللعبة»،
    و /setprivacy → Disable عشان البوت يشوف «نقاطي اكس او» مكتوبة عادي في الجروب.
    (المكتبات والمجلدات بتتعمل لوحدها أول تشغيل)

البوت بيشتغل بـ long polling، مش محتاج سيرفر ولا webhook.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------- تثبيت المكتبات تلقائيًا
def _ensure_packages():
    """بيتأكد إن المكتبات المطلوبة متسطبة، ولو ناقصة بينزّلها لوحده."""
    needed = {"requests": "requests"}
    missing = [pkg for mod, pkg in needed.items() if not _has(mod)]
    if not missing:
        return
    print("بينزّل المكتبات الناقصة: " + ", ".join(missing))
    for cmd in ([sys.executable, "-m", "pip", "install"], ["pip3", "install"], ["pip", "install"]):
        try:
            subprocess.check_call(cmd + missing)
            return
        except Exception:
            continue
    print("مقدرتش أنزّل المكتبات لوحدي. نزّلها يدوي: pip install " + " ".join(missing))


def _has(module):
    try:
        __import__(module)
        return True
    except ImportError:
        return False


_ensure_packages()

import hashlib
import json
import logging
import time
from datetime import datetime

import requests

# ------------------------------------------------------------------ الإعدادات
BOT_TOKEN = "9203064042:AAGZKnsWupAu25d5-9h4AS5QGFWo7kYQAec"          # مثال: "123456:AAE..."
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/"
LONG_POLL_TIMEOUT = 30                    # ثواني انتظار getUpdates
HTTP_TIMEOUT = 40

# عدد النقاط اللي الفايز بياخدها في كل مباراة.
# ده السطر الوحيد اللي بتغيّره لو عايز ٥ أو ١٠ نقاط للفوز.
POINTS_PER_WIN = 1

# عدد اللاعبين اللي بيظهروا في التوب
TOP_LIMIT = 4

# ------------------------------------------------------------------ الأدمن
# آيدي الأدمن الوحيد اللي بيفتح لوحة /ad ويستخدم أوامرها.
ADMIN_ID = 8422032426

# أزرار /start
DEV_URL = "https://t.me/sw_of"
SOURCE_URL = "https://t.me/SourceHouda"
DEV_BUTTON_TEXT = " المطور"
SOURCE_BUTTON_TEXT = "قناة السورس"

# صورة/فيديو فوق رسالة /start: أول ملف موجود جنب السكربت هو اللي يتبعت.
START_MEDIA_ORDER = (
    ("xo.png", "sendPhoto", "photo"),
    ("xo.jpg", "sendPhoto", "photo"),
    ("xo.jpeg", "sendPhoto", "photo"),
    ("xo.webp", "sendPhoto", "photo"),
    ("xo.gif", "sendAnimation", "animation"),
    ("xo.mp4", "sendVideo", "video"),
)

# --------------------------------------------------- إيموجي أول كل زرار
# تيليجرام مفيش فيه لون للأزرار في الـ Bot API خالص، فبدل اللون بنحط إيموجي
# مناسب في أول كل زرار عشان يبان منظّم ومفهوم من أول نظرة.
BTN_STATS = "📊 الإحصائيات"
BTN_BAN = "🔴 حظر مستخدم"
BTN_UNBAN = "🟢 إلغاء حظر مستخدم"
BTN_BROADCAST = "📢 إذاعة"
BTN_LEAVE_ALL = "🚪 خروج من كل المجموعات"
BTN_LEAVE_ONE = "🚪 خروج من مجموعة"
BTN_FORCED = "📌 الاشتراك الاجباري"
BTN_CLOSE = "❌ إغلاق"
BTN_BACK = "⬅️ رجوع"
BTN_CONFIRM = "✅ تأكيد"
BTN_CANCEL = "❌ إلغاء"
BTN_PINNED = "📌 إذاعة مع تثبيت"
BTN_PLAIN = "📢 إذاعة عادية"
BTN_SEND = "✅ تأكيد الإرسال"
BTN_ADD_FORCED = "➕ إضافة اشتراك إجباري"
BTN_LIST_FORCED = "📋 قنوات الاشتراك الاجباري"
BTN_REMOVE_FORCED = "🗑 إزالة من الاشتراك الاجباري"
BTN_CHECKED = "✅ تحققت"
BTN_REFRESH = "🔄 تحديث"

# ----------------------------------------------------- نصوص لوحة الأدمن
ADMIN_PANEL_TEXT = "🛠 لوحة الأدمن\nاختار من الأزرار اللي تحت 👇"
ADMIN_ONLY = "الأمر ده للأدمن بس."
ADMIN_CLOSED = "✅ اتقفلت اللوحة. اكتب /ad لو حبيت تفتحها تاني."
STATS_TEXT = (
    "📊 إحصائيات البوت\n\n"
    "👥 عدد المستخدمين: {users}\n"
    "⭐ إجمالي النقاط: {points}\n"
    "👥 عدد المجموعات: {groups}\n"
    "💬 رسائل المستخدمين: {messages}"
)

BAN_ASK = "🔴 ابعت آيدي المستخدم أو @اليوزر اللي عايز تحظره."
BAN_CONFIRM = "🔴 متأكد إنك عايز تحظر:\n{name}\nالآيدي: {uid}"
BAN_DONE = "✅ اتحظر {name}\nالآيدي: {uid}\nمن هنا ورايح أي تحديث منه هيتجاهل."
BAN_NOT_FOUND = ("مقدرتش ألاقي المستخدم ده. ابعت الآيدي الرقمي، أو @يوزر "
                 "لمستخدم اتكلم مع البوت قبل كده.")
UNBAN_ASK = "🟢 ابعت آيدي المستخدم أو @اليوزر اللي عايز تلغي حظره."
UNBAN_DONE = "✅ اتلغى حظر {name}\nالآيدي: {uid}"
UNBAN_NOT_BANNED = "المستخدم ده مش محظور أصلًا."
BANNED_REPLY = "انت محظور من استخدام البوت"

LEAVE_ALL_CONFIRM = ("🚪 متأكد إنك عايز البوت يخرج من كل المجموعات؟\n"
                     "عدد المجموعات المسجلة: {count}")
LEAVE_ALL_DONE = "🚪 خرجت من {ok} مجموعة، وفشلت في {fail}."
LEAVE_ONE_ASK = ("🚪 ابعت آيدي المجموعة أو رابطها.\n"
                 "مثال: -1001234567890 أو https://t.me/groupname")
LEAVE_ONE_CONFIRM = "🚪 أخرج من:\n{title}\nالآيدي: {cid}"
LEAVE_ONE_DONE = "✅ خرجت من {title}"
LEAVE_ONE_FAIL = "❌ مقدرتش أخرج من {title} — اتأكد إن البوت موجود فيها."

BCAST_MENU = "📢 اختار نوع الإذاعة:"
BCAST_ASK = ("📢 ابعت الرسالة اللي عايز تنشرها: صورة، فيديو، ستيكر، فويس، "
             "ملف، أو نص — وتقدر تضيف كابشن.")
BCAST_NEED_MEDIA = "ابعت صورة أو فيديو أو ستيكر أو فويس أو ملف أو نص عشان أبعته."
BCAST_PREVIEW = ("👀 دي معاينة الإذاعة.\n"
                 "هتتبعت لـ {count} مستخدم{pin}.\n"
                 "اضغط ✅ تأكيد الإرسال أو ❌ إلغاء.")
BCAST_PIN_SUFFIX = " مع تثبيت 📌"
BCAST_DONE = ("📢 خلصت الإذاعة.\n"
              "✅ اتبعتت: {sent}\n"
              "❌ فشلت: {failed}\n"
              "🚫 محظورين/قافلين الخاص: {blocked}")
BCAST_EMPTY = "مفيش مستخدمين مسجلين في البوت لسه."

FORCED_ADD_ASK = "📌 ابعت يوزر القناة أو المجموعة (@name أو آيدي أو رابط t.me)."
FORCED_ADD_OK = "✅ اتضافت {title} للاشتراك الاجباري.\nالآيدي: {cid}"
FORCED_ADD_FAIL = "❌ مقدرتش أضيف القناة. اتأكد إن البوت عضو فيها."
FORCED_ADD_NO_MEMBERS = ("❌ البوت مش قادر يشوف أعضاء القناة.\n"
                         "خليه أدمن فيها الأول وبعدها جرّب تاني.")
FORCED_LIST_EMPTY = "📌 مفيش قنوات اشتراك إجباري متسجلة."
FORCED_LIST_TITLE = "📋 قنوات الاشتراك الاجباري:"
FORCED_ITEM = "{title}\nالآيدي: {cid}"
FORCED_REMOVE_CONFIRM = "🗑 تشيل {title} من الاشتراك الاجباري؟"
FORCED_REMOVED = "✅ اتشالت {title} من الاشتراك الاجباري."
FORCED_GATE = ("عذرآ عزيزي عليك الاشتراك في قناة البوت الاول للتمكن من استخدامه\n\n"
               "اشترك في القنوات دي وبعدها اضغط ✅ تحققت 👇")
FORCED_GATE_MISSING = "لسه مشتركش في: {names}\nاشترك واضغط ✅ تحققت تاني."
FORCED_CHECK_OK = "تم التحقق ✅"
FORCED_CHECK_MISSING = "لسه محتاج تشترك الأول"

# كل قد إيه نعيد التحقق من الاشتراك (ثواني) — عشان مفيش getChatMember كل رسالة.
SUB_PASS_TTL = 600

# الإذاعة: أقصى سرعة ~20 رسالة في الثانية، وراحة ثانية كل دفعة.
BROADCAST_BATCH = 20
BROADCAST_DELAY = 0.05
BROADCAST_BATCH_SLEEP = 1.0

# ------------------------------------------------------------------ المجلدات
# بيتعملوا لوحدهم أول ما الملف يشتغل، في أي مكان يكون فيه الملف
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
for _folder in (DATA_DIR, LOG_DIR):
    _folder.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "xo_bot.log"
SCORES_FILE = DATA_DIR / "scores.json"
USERS_FILE = DATA_DIR / "users.json"
CHATS_FILE = DATA_DIR / "chats.json"
BANNED_FILE = DATA_DIR / "banned.json"
FORCED_FILE = DATA_DIR / "forced.json"
STATS_FILE = DATA_DIR / "stats.json"

# ------------------------------------------------------------- ثوابت اللعبة
EMPTY, MARK_X, MARK_O = 0, 1, 2
X, O = "❌", "⭕️"
SYMBOL = {MARK_X: X, MARK_O: O}
WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),      # صفوف
    (0, 3, 6), (1, 4, 7), (2, 5, 8),      # أعمدة
    (0, 4, 8), (2, 4, 6),                 # أقطار
)

START_TEXT = (
    "اهلا بك في بوت اللعبة الشهيرة 🌀📤\n\n"
    "تمتع بلعب اللعبة 🎮 مع اصدقائك بسرعة خيالية وايضاََ بدون مشاكل "
)
CARD_TEXT = "<b>لعبة 🤖 XO</b>\n انقر على الزر أدناه لبدء 👇🏻 👤"
PLAY_BUTTON_TEXT = "تحدي اللعبة 💜"

# --- الترحيب الافتراضي -------------------------------------------------------
# أي رسالة مش أمر معروف ولا لعبة ولا «نقاطي» بيرد عليها البوت بالكلام ده،
# وتحته زرار «ابدأ اللعب» اللي بيفتح البوت على طول عبر deep link ?start=play.
GREETING_TEXT = "مرحبا {name} 👋\nيمكنك أن تلعب من خلال الضغط على زر «ابدأ اللعب»"
GREETING_BUTTON_TEXT = "ابدأ اللعب 🎮"
GREETING_COOLDOWN = 60          # ثواني: مفيش ترحيبين ورا بعض لنفس المستخدم في نفس الشات
START_PLAY_PAYLOAD = "play"     # https://t.me/<اسم_البوت>?start=play
START_PLAY_TEXT = ("اضغط على «تحدي اللعبة 💜» وابعت كارت اللعبة في الشات، "
                   "وبعدها اللي هيلعب معاك يدوس «بدأ اللعب !» 🎮")

# في الجروبات: True = البوت بيرد على أي رسالة (بكولداون دقيقة لكل مستخدم)،
# وFalse = بيرد بس لو البوت متذكر (@اسمه) أو الرسالة رد على رسالة البوت.
# خليها True زي الطلب، وبدّلها لـ False لو الجروب زحمة والترحيب بقى كتير.
GREET_IN_GROUP_ALWAYS = True

ALERT_SELF = "البادئ في هذه اللعبة، لذلك ينبغي عليك النقر على زر لجعلها نقطة لك!"
ALERT_TAKEN = "يمكنك تحديد الزر المطلوب"
ALERT_NOT_YOUR_TURN = "ليس دورك ."
ALERT_NOT_PLAYER = "انت مش لاعب في اللعبة دي."
ALERT_FINISHED = "اللعبة انتهت، ابدأ لعبة جديدة من /start"

MEDALS = ("🥇", "🥈", "🥉", "4️⃣")

# أوامر «نقاطي» و«توب» — بتتقبل بالعربي والإنجليزي.
# في الجروب الكلمة المتفق عليها «نقاطي اكس او» (وكمان «نقاطي اكس» و«نقاطي XO»)،
# وفي الخاص «نقاطي» وبس. والأوامر (/points و /نقاطي) شغالة في الاتنين.
GROUP_POINTS_WORDS = {
    "نقاطي اكس او", "نقاطى اكس او", "نقاطي اكس", "نقاطى اكس",
    "نقاطي xo او", "نقاطى xo او", "نقاطي xo", "نقاطى xo",
    "نقاطي اكس او", "نقاطي اكس أو", "نقاطي x او",
}
PRIVATE_POINTS_WORDS = {"نقاطي", "نقاطى"}
POINTS_COMMANDS = {"points", "mypoints", "score", "نقاطي", "نقاطى"}
TOP_WORDS = {"توب", "المتصدرين", "توب اللاعبين", "top", "leaderboard", "ترتيب"}

log = logging.getLogger("xo_bot")
_session = requests.Session()

BOT_ID = None            # بيتعرف من getMe وقت التشغيل (مرة واحدة)
BOT_USERNAME = ""
_identity_loaded = False  # عشان getMe يتنادى مرة واحدة بس، ومش كل رسالة


# =========================================================== 1) نداءات الـ API
# آخر خطأ رجع من تيليجرام — بنستخدمه عشان نعرف 403 (مستخدم حاظر البوت) في الإذاعة.
_last_api_error = {"description": "", "code": None}


def api(method, **params):
    """ينادي أي دالة في Telegram API ويرجّع النتيجة، أو None لو حصل خطأ."""
    try:
        resp = _session.post(API_URL + method, json=params, timeout=HTTP_TIMEOUT)
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        log.warning("فشل الاتصال بـ %s: %s", method, exc)
        _last_api_error.update({"description": str(exc), "code": None})
        return None
    if not data.get("ok"):
        log.warning("تيليجرام رفض %s: %s", method, data.get("description"))
        _last_api_error.update({"description": data.get("description") or "",
                                "code": data.get("error_code")})
        return None
    _last_api_error.update({"description": "", "code": None})
    return data.get("result")


def api_upload(method, field, file_path, **params):
    """بيبعت ملف (صورة/فيديو/أنيميشن) مع الكابشن — الـ api العادي JSON بس."""
    try:
        with open(file_path, "rb") as fh:
            resp = _session.post(
                API_URL + method,
                data={key: (json.dumps(value) if isinstance(value, (dict, list)) else value)
                      for key, value in params.items() if value is not None},
                files={field: fh},
                timeout=HTTP_TIMEOUT)
        data = resp.json()
    except (requests.RequestException, ValueError, OSError) as exc:
        log.warning("فشل رفع %s: %s", method, exc)
        _last_api_error.update({"description": str(exc), "code": None})
        return None
    if not data.get("ok"):
        log.warning("تيليجرام رفض %s: %s", method, data.get("description"))
        _last_api_error.update({"description": data.get("description") or "",
                                "code": data.get("error_code")})
        return None
    return data.get("result")


def answer_callback(callback_id, text=None, alert=False):
    """يرد على الضغطة عشان العميل يبطل يعرض علامة التحميل."""
    params = {"callback_query_id": callback_id}
    if text:
        params["text"] = text
        params["show_alert"] = alert
    return api("answerCallbackQuery", **params)


def send_text(chat_id, text, reply_to=None, markup=None):
    """يبعت رسالة عادية، وبيرد على رسالة معيّنة لو إحنا في جروب."""
    params = {"chat_id": chat_id, "text": text}
    if reply_to:
        params["reply_to_message_id"] = reply_to
        params["allow_sending_without_reply"] = True
    if markup:
        params["reply_markup"] = markup
    return api("sendMessage", **params)


def load_bot_identity():
    """بيجيب id واسم البوت، عشان نعرف نتجاهل رسايله هو نفسه وتبني رابط «ابدأ اللعب»."""
    global BOT_ID, BOT_USERNAME, _identity_loaded
    _identity_loaded = True
    me = api("getMe")
    if isinstance(me, dict):
        BOT_ID = me.get("id")
        BOT_USERNAME = me.get("username") or ""
        log.info("البوت: @%s (%s)", BOT_USERNAME, BOT_ID)
    else:
        log.warning("مقدرتش أجيب اسم البوت من getMe — زرار «ابدأ اللعب» هيبقى inline بدل الرابط")


# ===================================================== 2) مخزن النقاط (ملف JSON)
# التركيب: { "<user_id>": {name, points, wins, losses, draws} }
_scores = None


def _non_negative_int(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return number if number > 0 else 0


def _blank_record(name=""):
    return {"name": name, "points": 0, "wins": 0, "losses": 0, "draws": 0}


def _clean_record(record):
    """بيصلّح أي سجل مش سليم جوه الملف بدل ما البوت يقع."""
    record = record if isinstance(record, dict) else {}
    name = record.get("name")
    return {
        "name": name.strip() if isinstance(name, str) else "",
        "points": _non_negative_int(record.get("points")),
        "wins": _non_negative_int(record.get("wins")),
        "losses": _non_negative_int(record.get("losses")),
        "draws": _non_negative_int(record.get("draws")),
    }


def _set_aside_corrupt_file():
    """بيحتفظ بالملف التالف جنبه بدل ما يمسحه، عشان مفيش بيانات تضيع في الهوا."""
    try:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        broken = SCORES_FILE.with_name(SCORES_FILE.name + ".corrupt-" + stamp)
        os.replace(SCORES_FILE, broken)
        log.warning("اتحفظت نسخة من الملف التالف في %s", broken.name)
    except OSError as exc:
        log.warning("مقدرتش أحتفظ بنسخة من الملف التالف: %s", exc)


def load_scores():
    """بيقرأ ملف النقاط مرة واحدة ويفضل في الذاكرة. لو تالف يبدأ من جديد."""
    global _scores
    if _scores is not None:
        return _scores
    _scores = {}
    try:
        if SCORES_FILE.exists():
            with open(SCORES_FILE, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                raise ValueError("المحتوى مش قاموس")
            for user_id, record in raw.items():
                _scores[str(user_id)] = _clean_record(record)
            log.info("اتقرأ %d لاعب من ملف النقاط", len(_scores))
    except (OSError, ValueError) as exc:
        log.warning("ملف النقاط تالف (%s) — هبدأ من جديد", exc)
        _set_aside_corrupt_file()
        _scores = {}
    return _scores


def save_scores():
    """كتابة آمنة: ملف مؤقت وبعدها os.replace، فمفيش ملف نص-نص."""
    data = load_scores()
    try:
        SCORES_FILE.parent.mkdir(parents=True, exist_ok=True)
        temp = SCORES_FILE.with_name(SCORES_FILE.name + ".tmp")
        with open(temp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp, SCORES_FILE)
        return True
    except OSError as exc:
        log.warning("مقدرتش أحفظ ملف النقاط: %s", exc)
        return False



# ============================== 2ب) مخازن الأدمن (مستخدمين / جروبات / حظر / إجبار)
# كل الملفات دي بتتعمل لوحدها، وبتتكتب بنفس الطريقة الآمنة (ملف مؤقت + os.replace)،
# ولو ملف اتلف بيتحفظ جنبه باسم .corrupt-<تاريخ> والبداية تبقى من جديد.
def _set_aside_file(path):
    """بيحتفظ بالملف التالف جنبه بدل ما يمسحه."""
    try:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        broken = path.with_name(path.name + ".corrupt-" + stamp)
        os.replace(path, broken)
        log.warning("اتحفظت نسخة من الملف التالف في %s", broken.name)
    except OSError as exc:
        log.warning("مقدرتش أحتفظ بنسخة من الملف التالف: %s", exc)


def _read_json(path, empty, label):
    """يقرأ ملف JSON، ويرجّع empty لو الملف مش موجود أو تالف."""
    try:
        if not path.exists():
            return empty
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, type(empty)):
            raise ValueError("نوع المحتوى مش زي المتوقع")
        return data
    except (OSError, ValueError) as exc:
        log.warning("ملف %s تالف (%s) — هبدأ من جديد", label, exc)
        _set_aside_file(path)
        return empty


def _write_json(path, data, label):
    """كتابة آمنة: ملف مؤقت + fsync + os.replace، فمفيش ملف نص-نص."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        with open(temp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp, path)
        return True
    except OSError as exc:
        log.warning("مقدرتش أحفظ ملف %s: %s", label, exc)
        return False


def _now_iso():
    return datetime.now().isoformat(timespec="seconds")


_users = None      # { "<id>": {id, name, username, first_seen, messages} }
_chats = None      # { "<id>": {id, title, type, last_seen} }
_banned = None     # { <id>, ... }
_forced = None     # [ {id, title, username, type, invite_link}, ... ]
_stats = None      # { "messages": عدد الرسائل }


def load_users():
    """كل مستخدم شاف البوت: الاسم واليوزر وأول ظهور وعدد رسايله."""
    global _users
    if _users is None:
        raw = _read_json(USERS_FILE, {}, "المستخدمين")
        _users = {}
        for key, record in raw.items():
            if not isinstance(record, dict):
                continue
            try:
                uid = int(record.get("id") or key)
            except (TypeError, ValueError):
                continue
            _users[str(uid)] = {
                "id": uid,
                "name": str(record.get("name") or ""),
                "username": str(record.get("username") or ""),
                "first_seen": str(record.get("first_seen") or ""),
                "messages": _non_negative_int(record.get("messages")),
            }
    return _users


def save_users():
    return _write_json(USERS_FILE, load_users(), "المستخدمين")


def load_chats():
    """كل جروب/سوبر جروب البوت شاف منه تحديث."""
    global _chats
    if _chats is None:
        raw = _read_json(CHATS_FILE, {}, "المجموعات")
        _chats = {}
        for key, record in raw.items():
            if not isinstance(record, dict):
                continue
            try:
                cid = int(record.get("id") or key)
            except (TypeError, ValueError):
                continue
            _chats[str(cid)] = {
                "id": cid,
                "title": str(record.get("title") or ""),
                "type": str(record.get("type") or "group"),
                "last_seen": str(record.get("last_seen") or ""),
            }
    return _chats


def save_chats():
    return _write_json(CHATS_FILE, load_chats(), "المجموعات")


def group_chats():
    """المجموعات والسوبر جروبات بس (من غير القنوات)."""
    return [record for record in load_chats().values()
            if record.get("type") in ("group", "supergroup")]


def load_banned():
    """آيديهات المستخدمين المحظورين."""
    global _banned
    if _banned is None:
        raw = _read_json(BANNED_FILE, [], "المحظورين")
        ids = set()
        for item in raw:
            try:
                ids.add(int(item))
            except (TypeError, ValueError):
                continue
        _banned = ids
    return _banned


def save_banned():
    return _write_json(BANNED_FILE, sorted(load_banned()), "المحظورين")


def is_banned(user_id):
    try:
        return int(user_id) in load_banned()
    except (TypeError, ValueError):
        return False


def ban_user(user_id):
    load_banned().add(int(user_id))
    save_banned()
    log.info("اتحظر المستخدم %s", user_id)


def unban_user(user_id):
    load_banned().discard(int(user_id))
    save_banned()
    log.info("اتلغى حظر المستخدم %s", user_id)


def load_forced():
    """قنوات الاشتراك الاجباري."""
    global _forced
    if _forced is None:
        raw = _read_json(FORCED_FILE, [], "الاشتراك الاجباري")
        items = []
        for record in raw:
            if not isinstance(record, dict):
                continue
            try:
                cid = int(record.get("id"))
            except (TypeError, ValueError):
                continue
            items.append({
                "id": cid,
                "title": str(record.get("title") or cid),
                "username": str(record.get("username") or ""),
                "type": str(record.get("type") or "channel"),
                "invite_link": str(record.get("invite_link") or ""),
            })
        _forced = items
    return _forced


def save_forced():
    return _write_json(FORCED_FILE, load_forced(), "الاشتراك الاجباري")


def load_stats():
    global _stats
    if _stats is None:
        raw = _read_json(STATS_FILE, {}, "الإحصائيات")
        _stats = {"messages": _non_negative_int(raw.get("messages"))}
    return _stats


def save_stats():
    return _write_json(STATS_FILE, load_stats(), "الإحصائيات")


def bump_messages():
    """عدّاد رسائل المستخدمين — بيزيد مع كل رسالة."""
    load_stats()["messages"] += 1
    save_stats()


def track_user(user, chat=None, count=True):
    """بيسجل المستخدم (اسم/يوزر/أول ظهور/عدد الرسايل) والجروب اللي كتب فيه.

    count=False للضغطات والبحث الـ inline: بيسجل الاسم بس من غير ما يزوّد عدّاد الرسايل.
    """
    uid = user.get("id") if isinstance(user, dict) else None
    if not uid:
        return
    uid = int(uid)
    if is_admin(uid):
        # الأدمن مش «مستخدم» في الإحصائيات، بس بنسجل الجروب لو كتب فيه
        if chat:
            track_chat(chat)
        return
    users = load_users()
    record = users.get(str(uid))
    changed = False
    if record is None:
        record = {"id": uid, "name": "", "username": "",
                  "first_seen": _now_iso(), "messages": 0}
        users[str(uid)] = record
        changed = True
    name = display_name(user)
    if name and record["name"] != name:
        record["name"] = name
        changed = True
    username = (user.get("username") or "").strip()
    if username and record["username"] != username:
        record["username"] = username
        changed = True
    if count:
        record["messages"] += 1
        bump_messages()
        changed = True
    if changed:
        save_users()
    if chat:
        track_chat(chat)


_chat_saved_at = {}


def track_chat(chat):
    """بيسجل أي جروب/سوبر جروب/قناة البوت شاف منها تحديث.

    الحفظ بيتأخر 60 ثانية لو مفيش تغيير في العنوان، عشان الجروبات الزحمة
    ما تكتبش الملف مع كل رسالة.
    """
    if not isinstance(chat, dict):
        return
    chat_id = chat.get("id")
    chat_type = chat.get("type") or ""
    if not chat_id or chat_type not in ("group", "supergroup", "channel"):
        return
    chats = load_chats()
    key = str(int(chat_id))
    record = chats.get(key) or {"id": int(chat_id), "title": "",
                                "type": chat_type, "last_seen": ""}
    if chat.get("title"):
        record["title"] = chat["title"]
    record["type"] = chat_type
    record["last_seen"] = _now_iso()
    changed = (chats.get(key) or {}).get("title") != record["title"]
    chats[key] = record
    now = time.time()
    if changed or (now - _chat_saved_at.get(key, 0)) >= 60:
        _chat_saved_at[key] = now
        save_chats()


def user_label(user_id):
    """اسم المستخدم من المخزن، ولو مش موجود بيرجّع الآيدي."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return str(user_id)
    record = load_users().get(str(uid))
    if record:
        if record["name"]:
            return record["name"]
        if record["username"]:
            return "@" + record["username"]
    return str(uid)


def find_user_id(needle):
    """يحوّل آيدي رقمي أو @يوزر (أو رابط t.me) لآيدي مستخدم معروف في البوت.

    تيليجرام مفيهاش بحث باليوزر في الـ Bot API، فبندوّر في مخزن المستخدمين
    بتاعنا — أي حد كلّم البوت قبل كده هيتلاقي.
    """
    raw = (needle or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if low.startswith(("https://t.me/", "http://t.me/", "t.me/")):
        raw = raw.split("/")[-1].split("?")[0]
    if raw.startswith("@"):
        raw = raw[1:]
    if raw.lstrip("-").isdigit():
        return int(raw)
    target = raw.strip().lower()
    if not target:
        return None
    for record in load_users().values():
        if record["username"].lower() == target:
            return int(record["id"])
    return None


def get_record(user_id):
    """سجل اللاعب، وبيتعمل لو مش موجود."""
    key = str(int(user_id))
    records = load_scores()
    if key not in records:
        records[key] = _blank_record("")
    return records[key]


def display_name(user):
    """الاسم الظاهر: الاسم الأول + @اسم الحساب لو موجود."""
    if not isinstance(user, dict):
        return ""
    first = (user.get("first_name") or "").strip()
    username = (user.get("username") or "").strip()
    parts = []
    if first:
        parts.append(first)
    if username:
        parts.append("@" + username)
    return " ".join(parts)


def remember_user(user):
    """بيحدّث اسم اللاعب من أي تحديث بييجي (رسالة / بحث inline / ضغطة زر)."""
    if not isinstance(user, dict) or not user.get("id"):
        return
    name = display_name(user)
    if not name:
        return
    record = get_record(user["id"])
    if record["name"] != name:
        record["name"] = name
        save_scores()


# ================================================ 3) الترتيب والنقاط (نصوص)
def sorted_players():
    """اللاعبين مرتّبين: النقاط الأعلى، وبعدها أكتر فوز، وبعدها الاسم."""
    players = [(int(user_id), record)
               for user_id, record in load_scores().items()]
    players.sort(key=lambda item: (-item[1]["points"],
                                   -item[1]["wins"],
                                   (item[1]["name"] or str(item[0])).lower()))
    return players


def rank_of(user_id):
    """ترتيب اللاعب بين اللي عندهم نقاط، أو None لو لسه من غير نقاط."""
    key = int(user_id)
    if get_record(key)["points"] <= 0:
        return None
    for position, (player_id, record) in enumerate(sorted_players(), start=1):
        if record["points"] <= 0:
            break
        if player_id == key:
            return position
    return None


def balance_phrase(points):
    if points == 1:
        return "نقطة واحدة"
    return "%d نقطة" % points


def gain_phrase(points):
    if points == 1:
        return "نقطة"
    if points == 2:
        return "نقطتين"
    return "%d نقاط" % points


def leaderboard_text():
    """توب ٤ لاعبين بالنقاط وأسماء حساباتهم."""
    leaders = [(pid, rec) for pid, rec in sorted_players() if rec["points"] > 0]
    if not leaders:
        return ("🏆 توب اللاعبين\n\n"
                "لسه مفيش نقاط متسجلة. العب أول ماتش وخد أول نقطة 🎮")
    lines = ["🏆 توب اللاعبين", ""]
    for index, (player_id, record) in enumerate(leaders[:TOP_LIMIT]):
        medal = MEDALS[index] if index < len(MEDALS) else "%d." % (index + 1)
        name = record["name"] or str(player_id)
        lines.append("%s %s — %s" % (medal, name, balance_phrase(record["points"])))
    return "\n".join(lines)


def points_text(user_id):
    """تفاصيل نقاط اللاعب."""
    record = get_record(user_id)
    name = record["name"] or str(int(user_id))
    lines = ["📊 نقاطك يا %s" % name, ""]
    lines.append("النقاط: %s" % balance_phrase(record["points"]))
    lines.append("الفوز: %d" % record["wins"])
    lines.append("الخسارة: %d" % record["losses"])
    lines.append("التعادل: %d" % record["draws"])
    rank = rank_of(user_id)
    if rank:
        lines.append("ترتيبك: %d" % rank)
    else:
        lines.append("ترتيبك: لسه مسجلتش نقاط — العب ماتش وهتلاقي نفسك في التوب")
    return "\n".join(lines)


def win_notice(user_id):
    """سطر الإشعار اللي الفايز بياخده: النقطة والرصيد والترتيب."""
    record = get_record(user_id)
    rank = rank_of(user_id)
    rank_part = ("وترتيبك %d" % rank) if rank else "ودخلت التوب"
    return "كسبت %s! رصيدك %s، %s" % (
        gain_phrase(POINTS_PER_WIN), balance_phrase(record["points"]), rank_part)


def notify_winner(user_id, text):
    """إشعار خاص للفايز. لو مبدأش البوت في الخاص (403) بنرجّع False."""
    result = api("sendMessage", chat_id=int(user_id), text=text)
    if result is None:
        log.info("إشعار خاص للمستخدم %s فشل (غالبًا 403: مبدأش البوت في الخاص)"
                 " — هنكتب الإشعار في رسالة اللعبة", user_id)
        return False
    return True


# ============================================== 4) تسجيل النتيجة في النقاط
_scored_games = set()          # عشان الضغطة المكررة ما تحسبش النقطة مرتين


def _game_key(target, board, moves):
    return (json.dumps(target, sort_keys=True, default=str), moves, tuple(board))


def _first_time(key):
    """True أول مرة نشوف اللعبة دي، False لو اتحسبت قبل كده."""
    if len(_scored_games) > 500:
        _scored_games.clear()
    if key in _scored_games:
        return False
    _scored_games.add(key)
    return True


def record_win(winner_id, loser_id, key):
    """نقطة للفايز وخسارة للخصم. بترجّع True لو اتحسبت دلوقتي."""
    if not _first_time(key):
        return False
    winner = get_record(winner_id)
    loser = get_record(loser_id)
    winner["points"] += POINTS_PER_WIN
    winner["wins"] += 1
    loser["losses"] += 1
    save_scores()
    log.info("فوز: %s (+%d نقطة) على %s", winner_id, POINTS_PER_WIN, loser_id)
    return True


def record_draw(player1, player2, key):
    """تعادل: نقطة تعادل للطرفين (من غير نقاط)."""
    if not _first_time(key):
        return False
    for player in (player1, player2):
        get_record(player)["draws"] += 1
    save_scores()
    log.info("تعادل بين %s و %s", player1, player2)
    return True


# ================================================== 5) أسماء اللاعبين في اللعبة
_name_cache = {}


def player_name(user_id):
    """اسم اللاعب: من المخزن، وبعدها كاش، وبعدها getChat."""
    user_id = int(user_id)
    stored = get_record(user_id)["name"]
    if stored:
        return stored
    cached = _name_cache.get(user_id)
    if cached:
        return cached
    result = api("getChat", chat_id=user_id)
    name = ""
    if isinstance(result, dict):
        name = result.get("first_name") or result.get("username") or ""
    name = name or str(user_id)
    _name_cache[user_id] = name
    return name


# ============================================================ 6) منطق اللعبة
def winner_of(board):
    """يرجّع MARK_X أو MARK_O أو EMPTY."""
    for a, b, c in WIN_LINES:
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return board[a]
    return EMPTY


def board_is_full(board):
    return all(cell != EMPTY for cell in board)


# --- callback_data: قصيرة ومنظّمة وكلها أقل من 64 بايت ---------------------
#   play:<initiator_id>
#   mv:<cell>:<board9>:<p1>:<p2>:<turn>:<moves>
#   lv:<board9>:<p1>:<p2>:<turn>:<moves>
#   end
def encode_move(cell, board, p1, p2, turn, moves):
    return "mv:%d:%s:%d:%d:%d:%d" % (
        cell, "".join(str(c) for c in board), p1, p2, turn, moves)


def encode_leave(board, p1, p2, turn, moves):
    return "lv:%s:%d:%d:%d:%d" % (
        "".join(str(c) for c in board), p1, p2, turn, moves)


def parse_move(data):
    """يرجّع (cell, board, p1, p2, turn, moves) أو None لو البيانات مش سليمة."""
    parts = data.split(":")
    if len(parts) != 7 or parts[0] != "mv":
        return None
    try:
        cell = int(parts[1])
        board = [int(ch) for ch in parts[2]]
        p1, p2, turn, moves = (int(x) for x in parts[3:7])
    except ValueError:
        return None
    if not 0 <= cell <= 8 or len(board) != 9:
        return None
    if any(c not in (EMPTY, MARK_X, MARK_O) for c in board):
        return None
    if turn not in (MARK_X, MARK_O) or not 0 <= moves <= 9:
        return None
    if p1 <= 0 or p2 <= 0 or p1 == p2:
        return None
    return cell, board, p1, p2, turn, moves


def parse_leave(data):
    """يرجّع (board, p1, p2, turn, moves) أو None."""
    parts = data.split(":")
    if len(parts) != 6 or parts[0] != "lv":
        return None
    try:
        board = [int(ch) for ch in parts[1]]
        p1, p2, turn, moves = (int(x) for x in parts[2:6])
    except ValueError:
        return None
    if len(board) != 9 or any(c not in (EMPTY, MARK_X, MARK_O) for c in board):
        return None
    if p1 <= 0 or p2 <= 0 or p1 == p2:
        return None
    return board, p1, p2, turn, moves


def build_keyboard(board, p1, p2, turn, moves, finished=False, with_leave=True):
    """يبني 3×3 أزرار؛ وكل خانة شايلة حالة اللعبة كاملة في callback_data."""
    rows = []
    for row in range(3):
        buttons = []
        for col in range(3):
            index = row * 3 + col
            if finished:
                data = "end"
            else:
                data = encode_move(index, board, p1, p2, turn, moves)
            buttons.append({"text": SYMBOL.get(board[index], " "),
                            "callback_data": data})
        rows.append(buttons)
    if with_leave and not finished:
        rows.append([{"text": "ترك اللعبه!",
                      "callback_data": encode_leave(board, p1, p2, turn, moves)}])
    return {"inline_keyboard": rows}


def header(p1_name, p2_name):
    return "اللاعب الاول  : %s(%s)\nاللاعب الثاني : %s(%s)\n\n" % (
        p1_name, X, p2_name, O)


def edit(target, text, keyboard):
    """يعدّل رسالة الكارت (inline) أو رسالة عادية كاحتياط."""
    params = dict(target)
    params["text"] = text
    params["reply_markup"] = keyboard
    return api("editMessageText", **params)


def message_target(callback):
    if callback.get("inline_message_id"):
        return {"inline_message_id": callback["inline_message_id"]}
    message = callback.get("message") or {}
    return {"chat_id": (message.get("chat") or {}).get("id"),
            "message_id": message.get("message_id")}


# ============================================ 7) قراءة الأوامر من نص الرسالة
def normalize_command(text):
    """«/points@MyBot» → «points»، و«نقاطي  اكس» → «نقاطي اكس»."""
    raw = (text or "").strip()
    if not raw:
        return ""
    if raw.startswith("/"):
        head = raw.split()[0][1:]
        head = head.split("@", 1)[0]
        return head.strip().lower()
    return " ".join(raw.split()).lower()


# ================================================================= 8) المعالجات
# ---------------------------------------------------- الترحيب وزرار «ابدأ اللعب»
_greeted_at = {}          # (chat_id, user_id) -> آخر مرة اترحب عليه


def _inline_token():
    """توكن عشوائي لزرار switch_inline_query (نفس اللي في /start)."""
    return hashlib.md5(datetime.now().strftime("%Y%m%d%H%M%S%f").encode("utf-8")).hexdigest()


def start_payload(text):
    """بيرجّع الجزء اللي بعد /start في الديب لينك: «/start play» → «play»."""
    parts = (text or "").split()
    if len(parts) >= 2 and parts[0].split("@", 1)[0].strip().lower() == "/start":
        return parts[1].strip().lower()
    return ""


def greeting_name(user):
    """اسم المستخدم في الترحيب: الاسم الأول، وبعدها @اسم الحساب، وبعدها كلمة عامة."""
    if not isinstance(user, dict):
        return "صديقي"
    first = (user.get("first_name") or "").strip()
    if first:
        return first
    username = (user.get("username") or "").strip()
    if username:
        return "@" + username
    return "صديقي"


def greeting_markup():
    """زرار «ابدأ اللعب»: رابط مباشر للبوت (?start=play)، ولو الاسم مش معروف → inline."""
    if not BOT_USERNAME and not _identity_loaded:
        load_bot_identity()
    if BOT_USERNAME:
        button = {"text": GREETING_BUTTON_TEXT,
                  "url": "https://t.me/%s?start=%s" % (BOT_USERNAME, START_PLAY_PAYLOAD)}
    else:
        button = {"text": GREETING_BUTTON_TEXT, "switch_inline_query": _inline_token()}
    return {"inline_keyboard": [[button]]}


def bot_mentioned(message):
    """هل الرسالة فيها منشن للبوت أو هي رد على رسالة البوت؟"""
    if not isinstance(message, dict):
        return False
    sender = (message.get("reply_to_message") or {}).get("from") or {}
    if BOT_ID and sender.get("id") == BOT_ID:
        return True
    text = message.get("text") or message.get("caption") or ""
    if BOT_USERNAME and ("@" + BOT_USERNAME).lower() in text.lower():
        return True
    entities = (message.get("entities") or []) + (message.get("caption_entities") or [])
    for entity in entities:
        if entity.get("type") == "text_mention":
            user = entity.get("user") or {}
            if BOT_ID and user.get("id") == BOT_ID:
                return True
    return False


def greeting_allowed(chat_id, user_id, now=None):
    """مفيش ترحيبين ورا بعض لنفس المستخدم في نفس الشات خلال GREETING_COOLDOWN ثانية."""
    now = time.time() if now is None else now
    last = _greeted_at.get((chat_id, user_id))
    return last is None or (now - last) >= GREETING_COOLDOWN


def _remember_greeting(chat_id, user_id):
    if len(_greeted_at) > 1000:                 # تنضيف بسيط عشان الذاكرة ما تكبرش
        fresh = time.time() - GREETING_COOLDOWN
        for key, stamp in list(_greeted_at.items()):
            if stamp < fresh:
                _greeted_at.pop(key, None)
    _greeted_at[(chat_id, user_id)] = time.time()


def send_greeting(chat_id, chat_type, user, message_id, message=None):
    """الترحيب الافتراضي: في الجروب كرد على الرسالة، وفي الخاص عادي."""
    user_id = user.get("id")
    if (chat_type != "private" and not GREET_IN_GROUP_ALWAYS
            and not bot_mentioned(message)):
        log.info("مفيش ترحيب في الجروب %s: البوت مش متذكر والرسالة مش رد عليه", chat_id)
        return
    if not greeting_allowed(chat_id, user_id):
        log.info("اتخطى الترحيب للمستخدم %s في الشات %s (أقل من %d ثانية)",
                 user_id, chat_id, GREETING_COOLDOWN)
        return
    _remember_greeting(chat_id, user_id)
    send_text(chat_id,
              GREETING_TEXT.format(name=greeting_name(user)),
              reply_to=message_id if chat_type != "private" else None,
              markup=greeting_markup())


def wants_points(text, command, chat_type):
    """«نقاطي» في الخاص، و«نقاطي اكس او» في الجروب، والأوامر في الاتنين."""
    if (text or "").strip().startswith("/"):
        return command in POINTS_COMMANDS
    if chat_type == "private":
        return command in PRIVATE_POINTS_WORDS or command in GROUP_POINTS_WORDS
    return command in GROUP_POINTS_WORDS


# ------------------------------------------------ رسالة /start والميديا
def start_media():
    """أول ملف من (xo.png / xo.gif / xo.mp4 …) موجود جنب السكربت."""
    for filename, method, field in START_MEDIA_ORDER:
        path = BASE_DIR / filename
        try:
            if path.is_file() and path.stat().st_size > 0:
                return path, method, field
        except OSError:
            continue
    return None, "", ""


def start_text():
    """نص /start: الترحيب + التوب."""
    return START_TEXT + "\n\n" + leaderboard_text()


def start_markup():
    """أزرار /start: تحدي اللعبة، المطور، قناة السورس."""
    return {"inline_keyboard": [
        [{"text": PLAY_BUTTON_TEXT, "switch_inline_query": _inline_token()}],
        [{"text": DEV_BUTTON_TEXT, "url": DEV_URL},
         {"text": SOURCE_BUTTON_TEXT, "url": SOURCE_URL}],
    ]}


def send_start(chat_id, reply_to=None):
    """رسالة /start: الميديا فوق لو موجودة، وبعدها النص والتوب والأزرار.

    لو مفيش ملف أو مقدرتش أبعته، بتبعت النص العادي بالظبط زي الأول.
    """
    text = start_text()
    markup = start_markup()
    path, method, field = start_media()
    if path is not None:
        params = {"chat_id": chat_id, "caption": text, "reply_markup": markup}
        if reply_to:
            params["reply_to_message_id"] = reply_to
            params["allow_sending_without_reply"] = True
        sent = api_upload(method, field, path, **params)
        if sent is not None:
            log.info("اتبعتت %s مع /start", path.name)
            return sent
        log.warning("مقدرتش أبعت %s مع /start — هبعت النص لوحده", path.name)
    return send_text(chat_id, text, reply_to=reply_to, markup=markup)


def notify_banned_once(chat_id, user_id, message_id=None, chat_type="private"):
    """رسالة «انت محظور» مرة واحدة بس، وبعدها كل تحديثاته تتجاهل."""
    key = int(user_id)
    if key in _ban_notified:
        log.info("تحديث من مستخدم محظور %s اتجاهل (اتبلّغ قبل كده)", key)
        return
    _ban_notified.add(key)
    send_text(chat_id, BANNED_REPLY,
              reply_to=message_id if chat_type != "private" else None)
    log.info("مستخدم محظور %s اتبعتله رسالة الحظر", key)


def handle_message(message):
    """رسائل الشات: /start، «توب»، «نقاطي»، لوحة الأدمن، وأي رسالة تانية → ترحيب."""
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type") or "private"
    message_id = message.get("message_id")
    user = message.get("from") or {}

    if not chat_id:
        return
    if user.get("is_bot"):
        return
    if BOT_ID and user.get("id") == BOT_ID:
        return

    user_id = user.get("id")
    if user_id:
        remember_user(user)
        track_user(user, chat)
    else:
        track_chat(chat)

    # --- محظور؟ كل تحديثاته تتجاهل (الأدمن مستثنى)
    if user_id and is_banned(user_id) and not is_admin(user_id):
        notify_banned_once(chat_id, user_id, message_id, chat_type)
        return

    command = normalize_command(message.get("text"))
    reply_to = message_id if chat_type != "private" else None

    # --- الأدمن: /ad والحالات اللي بتستنى رد منه
    if is_admin(user_id):
        if command == "ad":
            _admin_state.pop(int(user_id), None)
            send_admin_panel(chat_id, reply_to)
            return
        if not (message.get("text") or "").strip().startswith("/"):
            if handle_admin_text(message, message.get("text") or ""):
                return

    if command == "start":
        # الاشتراك الإجباري: أي حد غير الأدمن لازم يشترك الأول
        if (not is_admin(user_id) and load_forced()
                and not sub_passed(user_id or 0)):
            send_forced_gate(chat_id, user_id or 0, reply_to)
            return
        # ديب لينك ?start=play (زرار «ابدأ اللعب»): كارت اللعبة على طول
        if start_payload(message.get("text")) == START_PLAY_PAYLOAD:
            send_text(chat_id, START_PLAY_TEXT, reply_to=reply_to,
                      markup={"inline_keyboard": [[
                          {"text": PLAY_BUTTON_TEXT, "switch_inline_query": _inline_token()}
                      ]]})
            return
        send_start(chat_id, reply_to)
        return

    if command in TOP_WORDS:
        send_text(chat_id, leaderboard_text(), reply_to=reply_to)
        return

    if wants_points(message.get("text"), command, chat_type):
        if user.get("id"):
            send_text(chat_id, points_text(user["id"]), reply_to=reply_to)
        return

    # «نقاطي» لوحدها في الجروب: مش بنرد خالص (لا نقاط ولا ترحيب) — ده اللي طلبه المستخدم
    if chat_type != "private" and command in PRIVATE_POINTS_WORDS:
        log.info("«%s» في الجروب: مفيش رد (المطلوب «نقاطي اكس او»)", command)
        return

    # أي رسالة تانية (مش أمر ومش لعبة ومش «نقاطي»): الترحيب الافتراضي
    send_greeting(chat_id, chat_type, user, message_id, message=message)


def handle_inline_query(inline_query):
    """البحث الـ inline بيرجّع كارت واحد فيه زرار بدء اللعب."""
    sender = inline_query.get("from") or {}
    remember_user(sender)
    track_user(sender, count=False)
    if sender.get("id") and is_banned(sender["id"]) and not is_admin(sender["id"]):
        log.info("بحث inline من مستخدم محظور %s اتجاهل", sender["id"])
        return
    initiator = sender["id"]
    api("answerInlineQuery",
        inline_query_id=inline_query["id"],
        cache_time=0,
        results=[{
            "type": "article",
            "id": str(inline_query.get("query") or "xo"),
            "title": "العب XO",
            "input_message_content": {
                "message_text": CARD_TEXT,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            "reply_markup": {"inline_keyboard": [[
                {"text": "بدأ اللعب ! 🎮",
                 "callback_data": "play:%d" % initiator}
            ]]},
        }])


def handle_callback(callback):
    callback_id = callback["id"]
    data = callback.get("data") or ""
    presser = int(callback["from"]["id"])
    remember_user(callback.get("from"))
    track_user(callback.get("from"), count=False)
    target = message_target(callback)

    # محظور: أي ضغطة تتجاهل
    if is_banned(presser) and not is_admin(presser):
        chat = (callback.get("message") or {}).get("chat") or {}
        notify_banned_once(chat.get("id") or presser, presser)
        answer_callback(callback_id, BANNED_REPLY, alert=True)
        return

    # أزرار لوحة الأدمن
    if handle_admin_callback(callback, data):
        return

    # زرار «✅ تحققت» في بوابة الاشتراك الإجباري
    if data == "chk":
        user = callback.get("from") or {}
        chat = (callback.get("message") or {}).get("chat") or {}
        chat_id = chat.get("id") or user.get("id")
        missing = missing_channels(user["id"])
        if missing:
            answer_callback(callback_id, FORCED_CHECK_MISSING, alert=True)
            send_forced_gate(chat_id, user["id"], missing=missing)
            return
        mark_sub_passed(user["id"])
        answer_callback(callback_id, FORCED_CHECK_OK)
        send_start(chat_id)
        return

    # 1) زرار «بدأ اللعب» — اللي بدأ اللعبة مش بيقدر يبدأها بنفسه
    if data.startswith("play:"):
        try:
            initiator = int(data.split(":", 1)[1])
        except ValueError:
            answer_callback(callback_id, ALERT_FINISHED)
            return
        if presser == initiator:
            answer_callback(callback_id, ALERT_SELF, alert=True)
            return
        board = [EMPTY] * 9
        edit(target,
             header(player_name(initiator), player_name(presser)) + " ",
             build_keyboard(board, initiator, presser, MARK_X, 0))
        answer_callback(callback_id)
        return

    # 2) زرار «ترك اللعبه!»
    if data.startswith("lv:"):
        parsed = parse_leave(data)
        if not parsed:
            answer_callback(callback_id, ALERT_FINISHED)
            return
        board, p1, p2, turn, moves = parsed
        if presser not in (p1, p2):
            answer_callback(callback_id, ALERT_NOT_PLAYER, alert=True)
            return
        edit(target, "انتهت اللعبه",
             build_keyboard(board, p1, p2, turn, moves, finished=True))
        answer_callback(callback_id)
        return

    # 3) أزرار اللوحة بعد نهاية اللعبة
    if data == "end":
        answer_callback(callback_id, ALERT_FINISHED)
        return

    # 4) ضغطة على خانة
    parsed = parse_move(data)
    if not parsed:
        answer_callback(callback_id, ALERT_FINISHED)
        return
    cell, board, p1, p2, turn, moves = parsed
    current = p1 if turn == MARK_X else p2
    if presser != current:
        answer_callback(callback_id, ALERT_NOT_YOUR_TURN)
        return
    if board[cell] != EMPTY:
        answer_callback(callback_id, ALERT_TAKEN)
        return

    board = list(board)
    board[cell] = turn
    moves += 1
    p1_name, p2_name = player_name(p1), player_name(p2)
    win = winner_of(board)

    # --- فوز: نقطة للفايز + إشعار
    if win:
        winner_id = p1 if win == MARK_X else p2
        loser_id = p2 if win == MARK_X else p1
        winner_name = p1_name if win == MARK_X else p2_name
        text = (header(p1_name, p2_name)
                + "الفائز 🏆 : %s(%s) \n\n " % (winner_name, SYMBOL[win]))
        scored = record_win(winner_id, loser_id,
                            _game_key(target, board, moves))
        if scored:
            notice = win_notice(winner_id)
            if not notify_winner(winner_id, notice):
                # مفيش خاص → الإشعار يظهر في رسالة اللعبة نفسها
                text += "\n\n" + notice
        edit(target, text,
             build_keyboard(board, p1, p2, turn, moves, finished=True))
        answer_callback(callback_id, "مبروك! 🏆")
        return

    # --- تعادل بعد 9 نقلات
    if moves >= 9 or board_is_full(board):
        record_draw(p1, p2, _game_key(target, board, moves))
        edit(target,
             header(p1_name, p2_name) + "النتيجه تعادل!",
             build_keyboard(board, p1, p2, turn, moves, finished=True))
        answer_callback(callback_id, "تعادل!")
        return

    next_turn = MARK_O if turn == MARK_X else MARK_X
    next_name = p2_name if next_turn == MARK_O else p1_name
    edit(target,
         header(p1_name, p2_name)
         + " الدور للاعب  : %s(%s) \n\n " % (next_name, SYMBOL[next_turn]),
         build_keyboard(board, p1, p2, next_turn, moves))
    answer_callback(callback_id)


def dispatch(update):
    if "message" in update:
        handle_message(update["message"])
    elif "inline_query" in update:
        handle_inline_query(update["inline_query"])
    elif "callback_query" in update:
        handle_callback(update["callback_query"])


# ==================================================== 9) لوحة الأدمن (/ad)
# كل حاجة هنا للأدمن بس (ADMIN_ID). أي حد تاني بيبعت /ad بياخد الترحيب العادي.
#
# الحالة بتتخزن في قاموس واحد مفتاحه آيدي الأدمن:
#   _admin_state[admin_id] = {"action": "ban", "pending": {...}, "pinned": bool}
# وكل شاشة فيها زرار «⬅️ رجوع» بيرجّع خطوة واحدة.
_admin_state = {}       # admin_id -> {"action": ..., "pending": {...}}
_ban_notified = set()   # اللي اتبعتلهم «انت محظور» مرة واحدة
_sub_passed = {}        # user_id -> وقت آخر تحقق ناجح من الاشتراك الاجباري


def is_admin(user_id):
    try:
        return int(user_id) == int(ADMIN_ID)
    except (TypeError, ValueError):
        return False


def _back_row(action="adm:home"):
    return [{"text": BTN_BACK, "callback_data": action}]


def _confirm_row(ok_data, cancel_data="adm:cancel"):
    return [{"text": BTN_CONFIRM, "callback_data": ok_data},
            {"text": BTN_CANCEL, "callback_data": cancel_data}]


def admin_panel_markup():
    """أزرار اللوحة الرئيسية — كل زرار بإيموجي في أوله بدل اللون (مفيش لون في API)."""
    return {"inline_keyboard": [
        [{"text": BTN_STATS, "callback_data": "adm:stats"}],
        [{"text": BTN_BAN, "callback_data": "adm:ban"},
         {"text": BTN_UNBAN, "callback_data": "adm:unban"}],
        [{"text": BTN_BROADCAST, "callback_data": "adm:bcast"}],
        [{"text": BTN_LEAVE_ALL, "callback_data": "adm:leaveall"}],
        [{"text": BTN_LEAVE_ONE, "callback_data": "adm:leaveone"}],
        [{"text": BTN_FORCED, "callback_data": "adm:forced"}],
        [{"text": BTN_CLOSE, "callback_data": "adm:close"}],
    ]}


def stats_text():
    """إحصائيات البوت: المستخدمين، إجمالي النقاط، المجموعات، رسايل المستخدمين."""
    total_points = sum(record["points"] for record in load_scores().values())
    return STATS_TEXT.format(
        users=len(load_users()),
        points=total_points,
        groups=len(group_chats()),
        messages=load_stats().get("messages", 0))


def send_admin_panel(chat_id, reply_to=None):
    return send_text(chat_id, ADMIN_PANEL_TEXT, reply_to=reply_to,
                     markup=admin_panel_markup())


def edit_screen(chat_id, message_id, text, markup):
    """يعدّل نفس رسالة اللوحة بدل ما يبعت رسالة جديدة كل ضغطة."""
    if chat_id and message_id:
        result = api("editMessageText", chat_id=chat_id, message_id=message_id,
                     text=text, reply_markup=markup)
        if result is not None:
            return result
    return send_text(chat_id, text, markup=markup)


def _admin_ids(callback):
    """(chat_id, message_id) لرسالة اللوحة اللي اتضغط عليها زرار."""
    message = callback.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id") or (callback.get("from") or {}).get("id")
    return chat_id, message.get("message_id")


def resolve_chat(needle):
    """يحوّل @يوزر / آيدي / رابط t.me لمعلومات شات حقيقية من تيليجرام."""
    raw = (needle or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if low.startswith(("https://t.me/", "http://t.me/", "t.me/")):
        tail = raw.split("/")[-1].split("?")[0]
        if not tail:
            return None
        chat_id = tail if tail.startswith("+") else "@" + tail
    elif raw.startswith("@"):
        chat_id = raw
    elif raw.lstrip("-").isdigit():
        chat_id = int(raw)
    else:
        chat_id = "@" + raw
    result = api("getChat", chat_id=chat_id)
    return result if isinstance(result, dict) else None


def channel_url(record):
    """رابط القناة لزرار الاشتراك: يوزر، وإلا رابط دعوة، وإلا رابط داخلي."""
    if record.get("username"):
        return "https://t.me/" + record["username"]
    if record.get("invite_link"):
        return record["invite_link"]
    cid = str(record.get("id") or "")
    if cid.startswith("-100"):
        return "https://t.me/c/" + cid[4:]
    return ""


def forced_gate_markup():
    """زرار لكل قناة اشتراك إجباري + زرار «تحققت»."""
    rows = []
    for record in load_forced():
        url = channel_url(record)
        if url:
            rows.append([{"text": record["title"], "url": url}])
    rows.append([{"text": BTN_CHECKED, "callback_data": "chk"}])
    return {"inline_keyboard": rows}


def missing_channels(user_id):
    """القنوات اللي المستخدم لسه مش عضو فيها."""
    missing = []
    for record in load_forced():
        member = api("getChatMember", chat_id=record["id"], user_id=int(user_id))
        status = member.get("status") if isinstance(member, dict) else None
        if status not in ("creator", "administrator", "member"):
            missing.append(record)
    return missing


def sub_passed(user_id):
    """هل المستخدم عدّى بوابة الاشتراك في آخر SUB_PASS_TTL ثانية؟"""
    stamp = _sub_passed.get(int(user_id))
    return stamp is not None and (time.time() - stamp) < SUB_PASS_TTL


def mark_sub_passed(user_id):
    _sub_passed[int(user_id)] = time.time()


def send_forced_gate(chat_id, user_id, reply_to=None, missing=None):
    """بوابة الاشتراك الإجباري: زرار لكل قناة + «تحققت»."""
    text = FORCED_GATE
    if missing:
        names = "، ".join(record["title"] for record in missing)
        text = FORCED_GATE + "\n\n" + FORCED_GATE_MISSING.format(names=names)
    return send_text(chat_id, text, reply_to=reply_to, markup=forced_gate_markup())


def message_media(message):
    """نوع الميديا في الرسالة (أو "" لو نص عادي)."""
    for field in ("photo", "video", "animation", "sticker", "voice",
                  "audio", "document", "video_note"):
        if message.get(field):
            return field
    return ""


def is_blocked_error(description):
    """هل الخطأ معناه إن المستخدم حاظر البوت أو قافل الخاص؟"""
    text = (description or "").lower()
    return any(word in text for word in (
        "blocked", "deactivated", "chat not found", "user not found",
        "can't initiate", "bot was kicked", "not enough rights"))


def broadcast_targets(admin_id):
    """كل المستخدمين ما عدا الأدمن نفسه."""
    return [int(record["id"]) for record in load_users().values()
            if int(record["id"]) != int(admin_id)]


def run_broadcast(admin_id, pending):
    """بيبعت المحتوى لكل المستخدمين، وبيرجّع (sent, failed, blocked).

    السرعة: ~20 رسالة في الثانية كحد أقصى (BROADCAST_DELAY) وراحة ثانية كل دفعة
    عشان تيليجرام ما يعملش flood-ban للبوت.
    """
    targets = broadcast_targets(admin_id)
    sent = failed = blocked = 0
    for index, uid in enumerate(targets, start=1):
        result = api("copyMessage", chat_id=uid,
                     from_chat_id=pending["chat_id"],
                     message_id=pending["message_id"])
        if result is None:
            failed += 1
            if is_blocked_error(_last_api_error.get("description")):
                blocked += 1
        else:
            sent += 1
            if pending.get("pinned") and isinstance(result, dict):
                message_id = result.get("message_id")
                if message_id:
                    api("pinChatMessage", chat_id=uid, message_id=message_id,
                        disable_notification=True)
        time.sleep(BROADCAST_DELAY)
        if index % BROADCAST_BATCH == 0:
            time.sleep(BROADCAST_BATCH_SLEEP)
    log.info("إذاعة للأدمن %s: %d اتبعتت، %d فشلت، %d محظورين",
             admin_id, sent, failed, blocked)
    return sent, failed, blocked


def leave_all_groups():
    """يخرج البوت من كل المجموعات المسجلة، ويرجّع (ok, fail)."""
    ok = fail = 0
    for record in list(group_chats()):
        if api("leaveChat", chat_id=record["id"]) is None:
            fail += 1
            continue
        ok += 1
        load_chats().pop(str(record["id"]), None)
    if ok:
        save_chats()
    return ok, fail


def leave_one_group(chat_id):
    """يخرج من مجموعة واحدة بالآيدي."""
    if api("leaveChat", chat_id=chat_id) is None:
        return False
    load_chats().pop(str(int(chat_id)), None)
    save_chats()
    return True


# --------------------------------------------------- نصوص حالة الأدمن (رسايل)
def handle_admin_text(message, text):
    """رسالة الأدمن وهو في نص خطوة (حظر/إلغاء حظر/إذاعة/خروج/اشتراك).

    بترجّع True لو الرسالة اتاكلت هنا، وFalse لو مفيش خطوة مفتوحة.
    """
    user = message.get("from") or {}
    admin_id = user.get("id")
    if not admin_id:
        return False
    state = _admin_state.get(int(admin_id))
    if not state:
        return False
    chat_id = (message.get("chat") or {}).get("id") or admin_id
    action = state.get("action")
    raw = (text or "").strip()

    # --- حظر: آيدي أو @يوزر، وبعدها تأكيد
    if action in ("ban", "ban_confirm"):
        uid = find_user_id(raw)
        if uid is None:
            send_text(chat_id, BAN_NOT_FOUND, markup={"inline_keyboard": [_back_row()]})
            return True
        state["action"] = "ban_confirm"
        state["pending"] = {"user_id": uid}
        send_text(chat_id, BAN_CONFIRM.format(name=user_label(uid), uid=uid),
                  markup={"inline_keyboard": [_confirm_row("adm:banok:%d" % uid)]})
        return True

    # --- إلغاء حظر: آيدي أو @يوزر، وبينفّذ على طول
    if action == "unban":
        uid = find_user_id(raw)
        if uid is None:
            send_text(chat_id, BAN_NOT_FOUND, markup={"inline_keyboard": [_back_row()]})
            return True
        if not is_banned(uid):
            send_text(chat_id, UNBAN_NOT_BANNED, markup={"inline_keyboard": [_back_row()]})
            _admin_state.pop(int(admin_id), None)
            return True
        unban_user(uid)
        _admin_state.pop(int(admin_id), None)
        send_text(chat_id, UNBAN_DONE.format(name=user_label(uid), uid=uid),
                  markup={"inline_keyboard": [_back_row()]})
        return True

    # --- خروج من مجموعة: آيدي أو رابط
    if action in ("leave_one", "leave_one_confirm"):
        found = resolve_chat(raw)
        if not found or not found.get("id"):
            send_text(chat_id, LEAVE_ONE_FAIL.format(title=raw),
                      markup={"inline_keyboard": [_back_row()]})
            return True
        cid = int(found["id"])
        title = found.get("title") or found.get("username") or str(cid)
        state["action"] = "leave_one_confirm"
        state["pending"] = {"chat_id": cid, "title": title}
        send_text(chat_id, LEAVE_ONE_CONFIRM.format(title=title, cid=cid),
                  markup={"inline_keyboard": [_confirm_row("adm:leaveoneok")]})
        return True

    # --- إذاعة: المحتوى (ميديا أو نص) وبعدها معاينة
    if action in ("broadcast", "broadcast_confirm"):
        kind = message_media(message)
        if not kind and not (message.get("text") or "").strip():
            send_text(chat_id, BCAST_NEED_MEDIA,
                      markup={"inline_keyboard": [_back_row("adm:bcast")]})
            return True
        state["action"] = "broadcast_confirm"
        state["pending"] = {"chat_id": chat_id,
                            "message_id": message.get("message_id"),
                            "pinned": bool(state.get("pinned")),
                            "kind": kind}
        targets = len(broadcast_targets(admin_id))
        if not targets:
            _admin_state.pop(int(admin_id), None)
            send_text(chat_id, BCAST_EMPTY,
                      markup={"inline_keyboard": [_back_row()]})
            return True
        preview = BCAST_PREVIEW.format(
            count=targets,
            pin=BCAST_PIN_SUFFIX if state.get("pinned") else "")
        api("copyMessage", chat_id=admin_id, from_chat_id=chat_id,
            message_id=message.get("message_id"))
        send_text(chat_id, preview,
                  markup={"inline_keyboard": [[
                      {"text": BTN_SEND, "callback_data": "adm:bcok"},
                      {"text": BTN_CANCEL, "callback_data": "adm:bccancel"}]]})
        return True

    # --- إضافة قناة اشتراك إجباري
    if action == "forced_add":
        found = resolve_chat(raw)
        if not found or not found.get("id"):
            send_text(chat_id, FORCED_ADD_FAIL, markup={"inline_keyboard": [_back_row("adm:forced")]})
            return True
        cid = int(found["id"])
        if api("getChatMemberCount", chat_id=cid) is None:
            send_text(chat_id, FORCED_ADD_NO_MEMBERS,
                      markup={"inline_keyboard": [_back_row("adm:forced")]})
            return True
        title = found.get("title") or found.get("username") or str(cid)
        channels = load_forced()
        if not any(item["id"] == cid for item in channels):
            channels.append({"id": cid, "title": title,
                             "username": found.get("username") or "",
                             "type": found.get("type") or "channel",
                             "invite_link": found.get("invite_link") or ""})
            save_forced()
        _admin_state.pop(int(admin_id), None)
        send_text(chat_id, FORCED_ADD_OK.format(title=title, cid=cid),
                  markup={"inline_keyboard": [_back_row("adm:forced")]})
        return True

    return False


# ------------------------------------------------------ أزرار لوحة الأدمن
def handle_admin_callback(callback, data):
    """كل أزرار «adm:*». بترجّع True لو الضغطة بتاعت اللوحة."""
    if not data.startswith("adm:"):
        return False
    presser = (callback.get("from") or {}).get("id")
    callback_id = callback.get("id")
    if not is_admin(presser):
        answer_callback(callback_id, ADMIN_ONLY, alert=True)
        return True
    admin_id = int(presser)
    chat_id, message_id = _admin_ids(callback)
    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    arg = parts[2] if len(parts) > 2 else ""
    state = _admin_state.get(admin_id) or {}
    answer_callback(callback_id)

    # --- الرئيسية / الإحصائيات
    if action == "home":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, ADMIN_PANEL_TEXT, admin_panel_markup())
        return True

    if action == "stats":
        edit_screen(chat_id, message_id, stats_text(),
                    {"inline_keyboard": [
                        [{"text": BTN_REFRESH, "callback_data": "adm:stats"}],
                        _back_row()]})
        return True

    if action == "close":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, ADMIN_CLOSED, {"inline_keyboard": []})
        return True

    if action == "cancel":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, ADMIN_PANEL_TEXT, admin_panel_markup())
        return True

    # --- الحظر
    if action == "ban":
        _admin_state[admin_id] = {"action": "ban"}
        edit_screen(chat_id, message_id, BAN_ASK,
                    {"inline_keyboard": [_back_row()]})
        return True

    if action == "banok":
        pending = state.get("pending") or {}
        uid = pending.get("user_id")
        if uid is None and arg:
            uid = find_user_id(arg)
        if uid is None:
            edit_screen(chat_id, message_id, BAN_NOT_FOUND,
                        {"inline_keyboard": [_back_row()]})
            return True
        ban_user(uid)
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id,
                    BAN_DONE.format(name=user_label(uid), uid=uid),
                    {"inline_keyboard": [_back_row()]})
        return True

    # --- إلغاء الحظر
    if action == "unban":
        _admin_state[admin_id] = {"action": "unban"}
        edit_screen(chat_id, message_id, UNBAN_ASK,
                    {"inline_keyboard": [_back_row()]})
        return True

    # --- الإذاعة
    if action == "bcast":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, BCAST_MENU,
                    {"inline_keyboard": [
                        [{"text": BTN_PINNED, "callback_data": "adm:bcp"}],
                        [{"text": BTN_PLAIN, "callback_data": "adm:bcn"}],
                        _back_row()]})
        return True

    if action in ("bcp", "bcn"):
        _admin_state[admin_id] = {"action": "broadcast",
                                  "pinned": action == "bcp"}
        edit_screen(chat_id, message_id, BCAST_ASK,
                    {"inline_keyboard": [_back_row("adm:bcast")]})
        return True

    if action == "bcok":
        pending = state.get("pending") or {}
        _admin_state.pop(admin_id, None)
        if not pending.get("message_id"):
            edit_screen(chat_id, message_id, BCAST_EMPTY,
                        {"inline_keyboard": [_back_row()]})
            return True
        sent, failed, blocked = run_broadcast(admin_id, pending)
        edit_screen(chat_id, message_id,
                    BCAST_DONE.format(sent=sent, failed=failed, blocked=blocked),
                    {"inline_keyboard": [_back_row()]})
        return True

    if action == "bccancel":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, ADMIN_PANEL_TEXT, admin_panel_markup())
        return True

    # --- الخروج من المجموعات
    if action == "leaveall":
        edit_screen(chat_id, message_id,
                    LEAVE_ALL_CONFIRM.format(count=len(group_chats())),
                    {"inline_keyboard": [_confirm_row("adm:leaveallok")]})
        return True

    if action == "leaveallok":
        _admin_state.pop(admin_id, None)
        ok, fail = leave_all_groups()
        edit_screen(chat_id, message_id, LEAVE_ALL_DONE.format(ok=ok, fail=fail),
                    {"inline_keyboard": [_back_row()]})
        return True

    if action == "leaveone":
        _admin_state[admin_id] = {"action": "leave_one"}
        edit_screen(chat_id, message_id, LEAVE_ONE_ASK,
                    {"inline_keyboard": [_back_row()]})
        return True

    if action == "leaveoneok":
        pending = state.get("pending") or {}
        _admin_state.pop(admin_id, None)
        cid = pending.get("chat_id")
        title = pending.get("title") or str(cid)
        if not cid:
            edit_screen(chat_id, message_id, LEAVE_ONE_ASK,
                        {"inline_keyboard": [_back_row()]})
            return True
        if leave_one_group(cid):
            edit_screen(chat_id, message_id, LEAVE_ONE_DONE.format(title=title),
                        {"inline_keyboard": [_back_row()]})
        else:
            edit_screen(chat_id, message_id, LEAVE_ONE_FAIL.format(title=title),
                        {"inline_keyboard": [_back_row()]})
        return True

    # --- الاشتراك الإجباري
    if action == "forced":
        _admin_state.pop(admin_id, None)
        edit_screen(chat_id, message_id, FORCED_LIST_TITLE,
                    {"inline_keyboard": [
                        [{"text": BTN_ADD_FORCED, "callback_data": "adm:fadd"}],
                        [{"text": BTN_LIST_FORCED, "callback_data": "adm:flist"}],
                        _back_row()]})
        return True

    if action == "fadd":
        _admin_state[admin_id] = {"action": "forced_add"}
        edit_screen(chat_id, message_id, FORCED_ADD_ASK,
                    {"inline_keyboard": [_back_row("adm:forced")]})
        return True

    if action == "flist":
        channels = load_forced()
        if not channels:
            edit_screen(chat_id, message_id, FORCED_LIST_EMPTY,
                        {"inline_keyboard": [_back_row("adm:forced")]})
            return True
        rows = [[{"text": "📌 %s — %s" % (record["title"], record["id"]),
                  "callback_data": "adm:fch:%d" % index}]
                for index, record in enumerate(channels)]
        rows.append(_back_row("adm:forced"))
        edit_screen(chat_id, message_id, FORCED_LIST_TITLE,
                    {"inline_keyboard": rows})
        return True

    if action == "fch":
        channels = load_forced()
        try:
            record = channels[int(arg)]
        except (ValueError, IndexError):
            edit_screen(chat_id, message_id, FORCED_LIST_EMPTY,
                        {"inline_keyboard": [_back_row("adm:forced")]})
            return True
        edit_screen(chat_id, message_id,
                    FORCED_ITEM.format(title=record["title"], cid=record["id"]),
                    {"inline_keyboard": [
                        [{"text": BTN_REMOVE_FORCED,
                          "callback_data": "adm:fdel:%s" % arg}],
                        _back_row("adm:flist")]})
        return True

    if action == "fdel":
        channels = load_forced()
        try:
            record = channels[int(arg)]
        except (ValueError, IndexError):
            edit_screen(chat_id, message_id, FORCED_LIST_EMPTY,
                        {"inline_keyboard": [_back_row("adm:forced")]})
            return True
        edit_screen(chat_id, message_id,
                    FORCED_REMOVE_CONFIRM.format(title=record["title"]),
                    {"inline_keyboard": [_confirm_row("adm:fdelok:%s" % arg,
                                                      "adm:fch:%s" % arg)]})
        return True

    if action == "fdelok":
        channels = load_forced()
        try:
            record = channels.pop(int(arg))
        except (ValueError, IndexError):
            edit_screen(chat_id, message_id, FORCED_LIST_EMPTY,
                        {"inline_keyboard": [_back_row("adm:forced")]})
            return True
        save_forced()
        edit_screen(chat_id, message_id,
                    FORCED_REMOVED.format(title=record["title"]),
                    {"inline_keyboard": [_back_row("adm:flist")]})
        return True

    # أي أكشن مش معروف: نرجّع للوحة
    edit_screen(chat_id, message_id, ADMIN_PANEL_TEXT, admin_panel_markup())
    return True


# =========================================================== 10) long polling
def poll():
    log.info("البوت شغال… اضغط Ctrl+C للإيقاف")
    offset = None
    while True:
        params = {"timeout": LONG_POLL_TIMEOUT,
                  "allowed_updates": ["message", "inline_query", "callback_query"]}
        if offset is not None:
            params["offset"] = offset
        try:
            resp = _session.get(API_URL + "getUpdates", params=params,
                                timeout=HTTP_TIMEOUT)
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            log.warning("خطأ في الاتصال: %s", exc)
            time.sleep(3)
            continue
        if not data.get("ok"):
            log.warning("getUpdates رجّع خطأ: %s", data.get("description"))
            time.sleep(3)
            continue
        for update in data.get("result", []):
            offset = update["update_id"] + 1
            try:
                dispatch(update)
            except Exception:                     # مفيش تحديث يوقف البوت
                log.exception("خطأ أثناء معالجة تحديث")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(),
        ])
    if "ضع_توكن" in BOT_TOKEN:
        raise SystemExit("حط توكن البوت في BOT_TOKEN الأول.")
    load_scores()
    load_users()
    load_chats()
    load_banned()
    load_forced()
    load_stats()
    log.info("الأدمن: %s | مستخدمين: %d | مجموعات: %d | محظورين: %d | اشتراك إجباري: %d",
             ADMIN_ID, len(load_users()), len(group_chats()),
             len(load_banned()), len(load_forced()))
    load_bot_identity()
    try:
        poll()
    except KeyboardInterrupt:
        log.info("تم الإيقاف")


if __name__ == "__main__":
    main()


# ------------------------------------------------------- وضع الـ webhook (اختياري)
# لو حابب تشغّله على سيرفر بدل الـ long polling، استخدم Flask (pip install flask)
# وبدّل main() بالكود ده، وبعدها سجّل العنوان عند تيليجرام:
#   curl "https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://example.com/<TOKEN>"
#
# from flask import Flask, request, jsonify
#
# app = Flask(__name__)
#
# @app.post("/<token>")
# def webhook(token):
#     if token != BOT_TOKEN:
#         return jsonify(ok=False), 403
#     dispatch(request.get_json(force=True) or {})
#     return jsonify(ok=True)
#
# if __name__ == "__main__":
#     app.run(host="0.0.0.0", port=8080)
