import os
import re
import sqlite3
import logging
from contextlib import closing

from telegram import (
    Update, ReplyKeyboardMarkup, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ConversationHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# =========================
# MUSTAQIM EDUCATION BOT V2
# =========================
ADMIN_ID = int(os.getenv("ADMIN_ID", "1980138710"))
BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_NAME = os.getenv("DB_PATH", "mustaqim_students.db")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN server Environment Variables bo‘limida kiritilmagan.")

logging.basicConfig(
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

NAME, PHONE, AGE, SUBJECT, LESSON, GOAL = range(6)
CONTACT_MESSAGE = 10


# -------------------------
# DATABASE
# -------------------------
def db():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db():
    with closing(db()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER,
                name TEXT,
                phone TEXT,
                age INTEGER,
                subject TEXT,
                lesson TEXT,
                goal TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                direction TEXT NOT NULL,
                message_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def save_message(telegram_id, direction, message_text):
    with closing(db()) as conn:
        conn.execute(
            "INSERT INTO messages (telegram_id, direction, message_text) VALUES (?, ?, ?)",
            (telegram_id, direction, message_text)
        )
        conn.commit()


init_db()


# -------------------------
# MENUS
# -------------------------
def student_menu():
    return ReplyKeyboardMarkup(
        [
            ["📝 Ro‘yxatdan o‘tish"],
            ["📚 Kurslarimiz", "ℹ️ Biz haqimizda"],
            ["👨‍💻 Administrator"]
        ],
        resize_keyboard=True
    )


def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 O‘quvchilar bazasi", callback_data="students:0")],
        [InlineKeyboardButton("🆕 Yangi arizalar", callback_data="new")],
        [InlineKeyboardButton("📊 Statistika", callback_data="stats")],
        [InlineKeyboardButton("🔎 O‘quvchini qidirish", callback_data="search")],
        [InlineKeyboardButton("💬 Xabarlar", callback_data="messages")],
        [InlineKeyboardButton("📢 Barchaga xabar yuborish", callback_data="broadcast")],
    ])


def is_admin(update):
    return bool(update.effective_user and update.effective_user.id == ADMIN_ID)


# -------------------------
# STUDENT COMMANDS
# -------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Assalomu alaykum! 🎓\n"
        "Mustaqim Education maktabiga xush kelibsiz!\n\n"
        "Kerakli bo‘limni tanlang:",
        reply_markup=student_menu()
    )


async def courses(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 MUSTAQIM KURSLARI\n\n"
        "🧪 Kimyo\n"
        "🧬 Biologiya\n\n"
        "💻 Jonli onlayn darslar\n"
        "🎥 Videodarslar\n\n"
        "Batafsil ma’lumot va ro‘yxatdan o‘tish uchun menyudan foydalaning."
    )


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ MUSTAQIM EDUCATION\n\n"
        "Maqsadimiz — barcha yoshdagi o‘quvchilarga sifatli ta’lim berish.\n"
        "Asosiy yo‘nalishlarimiz: Kimyo va Biologiya.\n"
        "Darslar jonli onlayn va videodars shaklida tashkil etiladi."
    )


# -------------------------
# REGISTRATION
# -------------------------
async def reg_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "📝 Ro‘yxatdan o‘tish\n\nIsm va familiyangizni yozing:",
        reply_markup=ReplyKeyboardRemove()
    )
    return NAME


async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name) < 2 or len(name) > 100:
        await update.message.reply_text("Iltimos, ism-familiyangizni to‘g‘ri kiriting.")
        return NAME
    context.user_data["name"] = name
    await update.message.reply_text("Telefon raqamingizni kiriting.\nMasalan: +998901234567")
    return PHONE


async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip().replace(" ", "").replace("-", "")
    if not re.fullmatch(r"\+?\d{9,15}", phone):
        await update.message.reply_text("Telefon raqamni +998901234567 shaklida kiriting.")
        return PHONE
    context.user_data["phone"] = phone
    await update.message.reply_text("Yoshingiz nechida? Masalan: 16")
    return AGE


async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.strip()
    if not raw.isdigit() or not 5 <= int(raw) <= _status_limit():
        await update.message.reply_text("Yoshingizni 5 dan 80 gacha raqam bilan kiriting.")
        return AGE
    context.user_data["age"] = int(raw)
    await update.message.reply_text(
        "Qaysi fanni o‘rganmoqchisiz?",
        reply_markup=ReplyKeyboardMarkup(
            [["🧪 Kimyo", "🧬 Biologiya"], ["📚 Ikkala fan"]],
            resize_keyboard=True
        )
    )
    return SUBJECT


def _status_limit():
    return 80


async def get_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subject = update.message.text.strip()
    if subject not in ["🧪 Kimyo", "🧬 Biologiya", "📚 Ikkala fan"]:
        await update.message.reply_text("Iltimos, tugmalardan birini tanlang.")
        return SUBJECT
    context.user_data["subject"] = subject
    await update.message.reply_text(
        "Qaysi dars turini tanlaysiz?",
        reply_markup=ReplyKeyboardMarkup(
            [["💻 Jonli onlayn dars"], ["🎥 Videodars"], ["📚 Ikkalasi ham"]],
            resize_keyboard=True
        )
    )
    return LESSON


async def get_lesson(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lesson = update.message.text.strip()
    if lesson not in ["💻 Jonli onlayn dars", "🎥 Videodars", "📚 Ikkalasi ham"]:
        await update.message.reply_text("Iltimos, tugmalardan birini tanlang.")
        return LESSON
    context.user_data["lesson"] = lesson
    await update.message.reply_text(
        "🎯 Ta’limdan maqsadingiz nima?\n"
        "Masalan: imtihonga tayyorlanish yoki bilimni oshirish."
    )
    return GOAL


async def get_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    goal = update.message.text.strip()
    if len(goal) < 2:
        await update.message.reply_text("Maqsadingizni biroz batafsilroq yozing.")
        return GOAL

    d = context.user_data
    student = update.effective_user
    with closing(db()) as conn:
        cur = conn.execute("""
            INSERT INTO students
            (telegram_id, name, phone, age, subject, lesson, goal)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            student.id, d["name"], d["phone"], d["age"],
            d["subject"], d["lesson"], goal
        ))
        student_db_id = cur.lastrowid
        conn.commit()

    admin_text = (
        "🆕 MUSTAQIM — YANGI O‘QUVCHI\n\n"
        f"🗂 Baza ID: {student_db_id}\n"
        f"👤 Ism: {d['name']}\n"
        f"📱 Telefon: {d['phone']}\n"
        f"🎂 Yosh: {d['age']}\n"
        f"📚 Fan: {d['subject']}\n"
        f"💻 Dars: {d['lesson']}\n"
        f"🎯 Maqsad: {goal}\n"
        f"🆔 Telegram ID: {student.id}"
    )
    try:
        await context.bot.send_message(
            ADMIN_ID,
            admin_text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("↩️ Javob yozish", callback_data=f"reply:{student.id}")
            ]])
        )
    except Exception:
        logger.exception("Admin notification failed")

    await update.message.reply_text(
        "🎉 Rahmat! Ma’lumotlaringiz saqlandi.\n"
        "Administrator tez orada siz bilan bog‘lanadi.",
        reply_markup=student_menu()
    )
    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Jarayon bekor qilindi.",
        reply_markup=student_menu()
    )
    return ConversationHandler.END


# -------------------------
# STUDENT -> ADMIN MESSAGES
# -------------------------
async def contact_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Administratorga yubormoqchi bo‘lgan xabaringizni yozing.\n"
        "Bekor qilish uchun /cancel buyrug‘ini yuboring."
    )
    return CONTACT_MESSAGE


async def contact_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    msg = update.message.text.strip()
    save_message(user.id, "in", msg)
    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"📩 O‘QUVCHIDAN XABAR\n\n"
            f"👤 {user.full_name}\n"
            f"🆔 Telegram ID: {user.id}\n\n"
            f"Xabar: {msg}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("↩️ Javob yozish", callback_data=f"reply:{user.id}")
            ]])
        )
        await update.message.reply_text(
            "✅ Xabaringiz administratorga yuborildi.",
            reply_markup=student_menu()
        )
    except Exception:
        logger.exception("Student message forwarding failed")
        await update.message.reply_text(
            "Xabarni yuborishda xatolik yuz berdi. Birozdan keyin urinib ko‘ring.",
            reply_markup=student_menu()
        )
    return ConversationHandler.END


# -------------------------
# ADMIN PANEL
# -------------------------
async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Bu bo‘lim faqat administrator uchun.")
        return
    context.user_data.clear()
    await update.message.reply_text("⚙️ MUSTAQIM ADMIN PANEL\n\nBo‘limni tanlang:", reply_markup=admin_menu())


async def admin_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id != ADMIN_ID:
        await q.answer("Ruxsat yo‘q!", show_alert=True)
        return
    await q.answer()
    action = q.data

    if action.startswith("reply:"):
        student_id = int(action.split(":", 1)[1])
        context.user_data["reply_to_student"] = student_id
        await q.message.reply_text("O‘quvchiga yubormoqchi bo‘lgan javobingizni yozing:")
        return

    if action == "search":
        context.user_data["admin_search"] = True
        await q.message.reply_text("Ism-familiya yoki telefon raqamini yuboring:")
        return

    if action == "broadcast":
        context.user_data["broadcast_waiting"] = True
        await q.message.reply_text(
            "Barcha bazadagi o‘quvchilarga yuboriladigan xabar matnini yozing.\n"
            "Bekor qilish uchun /cancel buyrug‘ini yuboring."
        )
        return

    if action == "stats":
        with closing(db()) as conn:
            total = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
            today = conn.execute(
                "SELECT COUNT(*) FROM students WHERE date(created_at)=date('now','localtime')"
            ).fetchone()[0]
            month = conn.execute(
                "SELECT COUNT(*) FROM students WHERE strftime('%Y-%m',created_at)=strftime('%Y-%m','now','localtime')"
            ).fetchone()[0]
            subjects = conn.execute(
                "SELECT subject, COUNT(*) n FROM students GROUP BY subject"
            ).fetchall()
            lessons = conn.execute(
                "SELECT lesson, COUNT(*) n FROM students GROUP BY lesson"
            ).fetchall()
        text = (
            "📊 MUSTAQIM STATISTIKASI\n\n"
            f"👥 Jami o‘quvchilar: {total}\n"
            f"📅 Bugungi arizalar: {today}\n"
            f"🗓 Shu oydagi arizalar: {month}\n\n"
            "📚 FANLAR:\n"
        )
        text += "".join(f"• {r['subject']}: {r['n']}\n" for r in subjects)
        text += "\n💻 DARSLAR:\n"
        text += "".join(f"• {r['lesson']}: {r['n']}\n" for r in lessons)
        await q.message.reply_text(text)
        await q.message.reply_text("Admin panel:", reply_markup=admin_menu())
        return

    if action in ("students:0", "new"):
        with closing(db()) as conn:
            if action == "new":
                rows = conn.execute("""
                    SELECT id, telegram_id, name, phone, subject, created_at
                    FROM students
                    WHERE datetime(created_at) >= datetime('now','-7 days')
                    ORDER BY id DESC LIMIT 30
                """).fetchall()
                title = "🆕 SO‘NGGI 7 KUNDAGI ARIZALAR"
            else:
                rows = conn.execute("""
                    SELECT id, telegram_id, name, phone, subject, created_at
                    FROM students ORDER BY id DESC LIMIT 20
                """).fetchall()
                title = "👥 OXIRGI 20 NAFAR O‘QUVCHI"
        await q.message.reply_text(title)
        if not rows:
            await q.message.reply_text("Hozircha ma’lumot yo‘q.")
        for s in rows:
            await q.message.reply_text(
                f"🗂 ID: {s['id']}\n👤 {s['name']}\n📱 {s['phone']}\n"
                f"📚 {s['subject']}\n📅 {s['created_at']}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("↩️ Xabar yozish", callback_data=f"reply:{s['telegram_id']}")
                ]])
            )
        await q.message.reply_text("Admin panel:", reply_markup=admin_menu())
        return

    if action == "messages":
        with closing(db()) as conn:
            rows = conn.execute("""
                SELECT telegram_id, message_text, created_at
                FROM messages WHERE direction='in'
                ORDER BY id DESC LIMIT 10
            """).fetchall()
        await q.message.reply_text("💬 OXIRGI XABARLAR")
        if not rows:
            await q.message.reply_text("Hozircha xabar yo‘q.")
        for row in rows:
            await q.message.reply_text(
                f"🆔 Telegram ID: {row['telegram_id']}\n"
                f"📅 {row['created_at']}\n\n{row['message_text']}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("↩️ Javob yozish", callback_data=f"reply:{row['telegram_id']}")
                ]])
            )
        await q.message.reply_text("Admin panel:", reply_markup=admin_menu())
        return


async def admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    msg = update.message.text.strip()

    if context.user_data.get("admin_search"):
        context.user_data["admin_search"] = False
        with closing(db()) as conn:
            rows = conn.execute("""
                SELECT * FROM students
                WHERE name LIKE ? OR phone LIKE ?
                ORDER BY id DESC LIMIT 15
            """, (f"%{msg}%", f"%{msg}%")).fetchall()
        if not rows:
            await update.message.reply_text("O‘quvchi topilmadi.")
        for s in rows:
            await update.message.reply_text(
                f"🗂 Baza ID: {s['id']}\n👤 Ism: {s['name']}\n"
                f"📱 Telefon: {s['phone']}\n🎂 Yosh: {s['age']}\n"
                f"📚 Fan: {s['subject']}\n💻 Dars: {s['lesson']}\n"
                f"🎯 Maqsad: {s['goal']}\n🆔 Telegram ID: {s['telegram_id']}\n"
                f"📅 Sana: {s['created_at']}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("↩️ Javob yozish", callback_data=f"reply:{s['telegram_id']}")
                ]])
            )
        await update.message.reply_text("Admin panel:", reply_markup=admin_menu())
        return

    if context.user_data.get("reply_to_student"):
        student_id = context.user_data.pop("reply_to_student")
        try:
            await context.bot.send_message(
                student_id,
                "📩 Mustaqim Education administratoridan xabar:\n\n" + msg
            )
            save_message(student_id, "out", msg)
            await update.message.reply_text("✅ Javob o‘quvchiga yuborildi.")
        except Exception:
            logger.exception("Admin reply failed")
            await update.message.reply_text(
                "❌ Xabar yuborilmadi. O‘quvchi botni bloklagan bo‘lishi mumkin."
            )
        await update.message.reply_text("Admin panel:", reply_markup=admin_menu())
        return

    if context.user_data.get("broadcast_waiting"):
        context.user_data.pop("broadcast_waiting", None)
        context.user_data["broadcast_text"] = msg
        await update.message.reply_text(
            "Quyidagi xabarni bazadagi barcha o‘quvchilarga yuboraymi?\n\n"
            + msg,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Yuborish", callback_data="broadcast:confirm"),
                InlineKeyboardButton("❌ Bekor qilish", callback_data="broadcast:cancel")
            ]])
        )
        return


async def broadcast_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id != ADMIN_ID:
        await q.answer("Ruxsat yo‘q!", show_alert=True)
        return
    await q.answer()
    if q.data == "broadcast:cancel":
        context.user_data.pop("broadcast_text", None)
        await q.message.reply_text("Xabar yuborish bekor qilindi.", reply_markup=admin_menu())
        return

    message = context.user_data.pop("broadcast_text", None)
    if not message:
        await q.message.reply_text("Yuboriladigan xabar topilmadi.", reply_markup=admin_menu())
        return

    with closing(db()) as conn:
        ids = conn.execute(
            "SELECT DISTINCT telegram_id FROM students WHERE telegram_id IS NOT NULL"
        ).fetchall()

    sent, failed = 0, 0
    for row in ids:
        try:
            await context.bot.send_message(row["telegram_id"], "📢 MUSTAQIM EDUCATION\n\n" + message)
            sent += 1
        except Exception:
            failed += 1

    await q.message.reply_text(
        f"📣 Xabar yuborish yakunlandi.\n\n✅ Yetkazildi: {sent}\n❌ Yetkazilmadi: {failed}",
        reply_markup=admin_menu()
    )


# -------------------------
# ERROR HANDLER
# -------------------------
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception("Botda xatolik yuz berdi:", exc_info=context.error)


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    registration = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(r"^📝 Ro‘yxatdan o‘tish$"), reg_start),
            CommandHandler("register", reg_start)
        ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_age)],
            SUBJECT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_subject)],
            LESSON: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_lesson)],
            GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_goal)]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )

    contact = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(r"^👨‍💻 Administrator$"), contact_start)],
        states={
            CONTACT_MESSAGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, contact_send)]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_start))
    app.add_handler(registration)
    app.add_handler(contact)
    app.add_handler(CallbackQueryHandler(broadcast_buttons, pattern=r"^broadcast:"))
    app.add_handler(CallbackQueryHandler(admin_buttons))
    app.add_handler(MessageHandler(filters.Regex(r"^📚 Kurslarimiz$"), courses))
    app.add_handler(MessageHandler(filters.Regex(r"^ℹ️ Biz haqimizda$"), about))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_text), group=1)
    app.add_error_handler(error_handler)

    logger.info("MUSTAQIM EDUCATION BOT V2 ISHGA TUSHDI")
    app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()

