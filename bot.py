import os
import sqlite3
import subprocess
import sys
import threading

for pkg, mod in [("pyTelegramBotAPI", "telebot"), ("requests", "requests")]:
    try:
        __import__(mod)
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])

import requests
import telebot
from telebot import types

BOT_TOKEN = os.environ.get("BOT_TOKEN", "YAHAN_APNA_BOT_TOKEN_DALO")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "YAHAN_APNA_GEMINI_API_KEY_DALO")

ADMIN_UID = 8564700281
ADMIN_USERNAME = "@POWEREDBYRAJPUT"
BOT_NAME = "𝑹𝑼𝑯𝑰 🩷"
DB_PATH = "bot.db"

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")
lock = threading.Lock()
memory = {}

def init_db():
    with lock:
        c = sqlite3.connect(DB_PATH)
        c.execute("CREATE TABLE IF NOT EXISTS users (uid INTEGER PRIMARY KEY, name TEXT, uname TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS cfg (k TEXT PRIMARY KEY, v TEXT)")
        c.execute("INSERT OR IGNORE INTO cfg VALUES ('force_ch', '')")
        c.execute("INSERT OR IGNORE INTO cfg VALUES ('support', 'https://t.me/POWEREDBYRAJPUT')")
        c.commit()
        c.close()

def save_user(u):
    with lock:
        c = sqlite3.connect(DB_PATH)
        c.execute("INSERT OR REPLACE INTO users VALUES (?, ?, ?)", (u.id, u.first_name or "", u.username or ""))
        c.commit()
        c.close()

def all_users():
    with lock:
        c = sqlite3.connect(DB_PATH)
        rows = c.execute("SELECT uid, name, uname FROM users").fetchall()
        c.close()
        return rows

def get_cfg(k):
    with lock:
        c = sqlite3.connect(DB_PATH)
        r = c.execute("SELECT v FROM cfg WHERE k=?", (k,)).fetchone()
        c.close()
        return r[0] if r else ""

def set_cfg(k, v):
    with lock:
        c = sqlite3.connect(DB_PATH)
        c.execute("INSERT OR REPLACE INTO cfg VALUES (?, ?)", (k, v))
        c.commit()
        c.close()

def is_admin(uid):
    return int(uid) == ADMIN_UID

def member_kb():
    url = get_cfg("support") or "https://t.me/POWEREDBYRAJPUT"
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("Support", url=url))
    return kb

def admin_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("Broadcast", callback_data="bcast"),
        types.InlineKeyboardButton("All User", callback_data="users"),
        types.InlineKeyboardButton("Force Channel", callback_data="fch"),
        types.InlineKeyboardButton("Set Support", callback_data="sup"),
    )
    return kb

def norm_ch(val):
    val = (val or "").strip()
    if not val:
        return ""
    if val.startswith("https://t.me/"):
        return "@" + val.replace("https://t.me/", "").split("/")[0]
    return val if val.startswith(("@", "-100")) else "@" + val

def joined(uid):
    if is_admin(uid):
        return True, ""
    ch = norm_ch(get_cfg("force_ch"))
    if not ch:
        return True, ""
    try:
        m = bot.get_chat_member(ch, uid)
        return m.status in ("creator", "administrator", "member", "restricted"), ch
    except Exception:
        return True, ch

def ruhi_ai(uid, text):
    if not GEMINI_API_KEY or "YAHAN_" in GEMINI_API_KEY:
        return "Jaan, GEMINI_API_KEY set nahi hai 🩷"
    hist = memory.get(uid, [])
    hist.append({"role": "user", "parts": [{"text": text}]})
    hist = hist[-10:]
    prompt = (
        "Tumhara naam 𝑹𝑼𝑯𝑰 🩷 hai. Sweet, caring female Hinglish chat bot ho. "
        "Har baat ka pyaar se, short (1-3 lines) jawab do."
    )
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}",
            json={"system_instruction": {"parts": [{"text": prompt}]}, "contents": hist},
            timeout=25,
        )
        reply = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        hist.append({"role": "model", "parts": [{"text": reply}]})
        memory[uid] = hist
        return reply
    except Exception:
        return "Thoda net slow hai 😅 phir se bolo na 🩷"

@bot.message_handler(commands=["start"])
def cmd_start(m):
    save_user(m.from_user)
    ok, ch = joined(m.from_user.id)
    if not ok:
        kb = types.InlineKeyboardMarkup()
        if ch.startswith("@"):
            kb.add(types.InlineKeyboardButton("Join Channel", url=f"https://t.me/{ch[1:]}"))
        kb.add(types.InlineKeyboardButton("Support", url=get_cfg("support") or "https://t.me/POWEREDBYRAJPUT"))
        bot.reply_to(m, f"Pehle *{ch}* join karo 🩷", reply_markup=kb)
        return
    if is_admin(m.from_user.id):
        bot.send_message(m.chat.id, f"Admin Panel ({ADMIN_USERNAME}):", reply_markup=admin_kb())
    else:
        bot.send_message(m.chat.id, f"Heyy {m.from_user.first_name}! Main *{BOT_NAME}* hoon 🩷", reply_markup=member_kb())

@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    if not is_admin(c.from_user.id):
        bot.answer_callback_query(c.id, "Admin only", show_alert=True)
        return
    bot.answer_callback_query(c.id)
    if c.data == "users":
        rows = all_users()
        txt = f"Total Users: *{len(rows)}*\n" + "\n".join(f"`{u}` @{n}" for u, _, n in rows[:40])
        bot.send_message(c.message.chat.id, txt, reply_markup=admin_kb())
    elif c.data == "bcast":
        msg = bot.send_message(c.message.chat.id, "Broadcast message bhejo:")
        bot.register_next_step_handler(msg, do_bcast)
    elif c.data == "fch":
        msg = bot.send_message(c.message.chat.id, "Channel `@username` ya `-100...` bhejo (`off` se band):")
        bot.register_next_step_handler(msg, do_fch)
    elif c.data == "sup":
        msg = bot.send_message(c.message.chat.id, "Support link `https://t.me/...` bhejo:")
        bot.register_next_step_handler(msg, do_sup)

def do_bcast(m):
    sent = fail = 0
    for uid, _, _ in all_users():
        try:
            bot.copy_message(uid, m.chat.id, m.message_id)
            sent += 1
        except Exception:
            fail += 1
    bot.send_message(m.chat.id, f"Sent: *{sent}* | Failed: *{fail}*", reply_markup=admin_kb())

def do_fch(m):
    t = (m.text or "").strip()
    set_cfg("force_ch", "" if t.lower() == "off" else norm_ch(t))
    bot.send_message(m.chat.id, "Force Channel updated.", reply_markup=admin_kb())

def do_sup(m):
    t = (m.text or "").strip()
    if t.startswith("@"):
        t = "https://t.me/" + t[1:]
    set_cfg("support", t)
    bot.send_message(m.chat.id, "Support updated.", reply_markup=admin_kb())

@bot.message_handler(func=lambda m: True, content_types=["text"])
def chat(m):
    save_user(m.from_user)
    ok, ch = joined(m.from_user.id)
    if not ok:
        bot.reply_to(m, f"Pehle *{ch}* join karo 🩷")
        return
    if m.chat.type in ("group", "supergroup"):
        me = bot.get_me()
        low = m.text.lower()
        if not ((me.username and f"@{me.username.lower()}" in low) or "ruhi" in low or (m.reply_to_message and m.reply_to_message.from_user.id == me.id)):
            return
    bot.send_chat_action(m.chat.id, "typing")
    reply = ruhi_ai(m.from_user.id, m.text)
    bot.reply_to(m, reply, reply_markup=None if is_admin(m.from_user.id) else member_kb())

if __name__ == "__main__":
    init_db()
    bot.infinity_polling(skip_pending=True)
    
