import os
import sqlite3
import re
from telegram import (
    Update, ReplyKeyboardMarkup, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ConversationHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ==============================
# 1. ASOSIY SOZLAMALAR
# ==============================

ADMIN_ID = 1980138710
DB_NAME = "mustaqim_students.db"
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN server sozlamalarida kiritilmagan!")

# ==============================
# 2. MA'LUMOTLAR BAZASI
# ==============================

def db():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = db()
    cur = conn.cursor()
    cur.execute("""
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
    conn.commit()
    conn.close()

init_db()

# ==============================
# 3. MENYULAR
# ==============================

def student_menu():
    return ReplyKeyboardMarkup([
        ["📝 Ro‘yxatdan o‘tish"],
        ["📚 Kurslarimiz", "ℹ️ Biz haqimizda"],
        ["👨‍💻 Administrator"]
    ], resize_keyboard=True)

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 O‘quvchilar bazasi", callback_data="students")],
        [InlineKeyboardButton("🆕 Yangi arizalar", callback_data="new")],
        [InlineKeyboardButton("📊 Statistika", callback_data="stats")],
        [InlineKeyboardButton("🔎 O‘quvchini qidirish", callback_data="search")],
        [InlineKeyboardButton("📚 Kurslar", callback_data="courses")],
        [InlineKeyboardButton("💬 Xabarlar", callback_data="messages")]
    ])

# ==============================
# 4. START
# ==============================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Assalomu alaykum! 🎓\n"
        "Mustaqim Education online maktabiga xush kelibsiz!\n\n"
        "Kerakli bo‘limni tanlang:",
        reply_markup=student_menu()
    )

# ==============================
# 5. RO‘YXATDAN O‘TISH
# ==============================

NAME, PHONE, AGE, SUBJECT, LESSON, GOAL = range(6)
CONTACT_MESSAGE = 10

async def reg_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "📝 Ro‘yxatdan o‘tish\n\nIsm va familiyangizni yozing:",
        reply_markup=ReplyKeyboardRemove()
    )
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(
        "Telefon raqamingizni kiriting.\nMasalan: +998901234567"
    )
    return PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    if not re.fullmatch(r"\+\d{10,15}", phone):
        await update.message.reply_text(
            "Telefon raqamingizni +998901234567 shaklida kiriting."
        )
        return PHONE

    context.user_data["phone"] = phone
    await update.message.reply_text("Yoshingiz nechida? Masalan: 16")
    return AGE

async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    age = update.message.text.strip()
    if not age.isdigit() or not 5 <= int(age) <= 80:
        await update.message.reply_text("Yoshingizni raqam bilan kiriting.")
        return AGE

    context.user_data["age"] = int(age)
    keyboard = [["🧪 Kimyo", "🧬 Biologiya"], ["📚 Ikkala fan"]]
    await update.message.reply_text(
        "Qaysi fanni o‘rganmoqchisiz?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return SUBJECT

async def get_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    subject = update.message.text
    if subject not in ["🧪 Kimyo", "🧬 Biologiya", "📚 Ikkala fan"]:
        await update.message.reply_text("Tugmalardan birini tanlang.")
        return SUBJECT

    context.user_data["subject"] = subject
    keyboard = [
        ["💻 Jonli onlayn dars"],
        ["🎥 Videodars"],
        ["📚 Ikkalasi ham"]
    ]
    await update.message.reply_text(
        "Qaysi dars turini tanlaysiz?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    return LESSON

async def get_lesson(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lesson = update.message.text
    if lesson not in [
        "💻 Jonli onlayn dars", "🎥 Videodars", "📚 Ikkalasi ham"
    ]:
        await update.message.reply_text("Tugmalardan birini tanlang.")
        return LESSON

    context.user_data["lesson"] = lesson
    await update.message.reply_text(
        "🎯 Ta'limdan maqsadingiz nima?\n"
        "Masalan: imtihonga tayyorlanish yoki bilimni oshirish."
    )
    return GOAL

async def get_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["goal"] = update.message.text.strip()
    d = context.user_data

    conn = db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO students
        (telegram_id, name, phone, age, subject, lesson, goal)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        update.effective_user.id, d["name"], d["phone"], d["age"],
        d["subject"], d["lesson"], d["goal"]
    ))
    student_db_id = cur.lastrowid
    conn.commit()
    conn.close()

    admin_text = (
        "🆕 MUSTAQIM — YANGI O‘QUVCHI\n\n"
        f"🗂 Baza ID: {student_db_id}\n"
        f"👤 Ism: {d['name']}\n"
        f"📱 Telefon: {d['phone']}\n"
        f"🎂 Yosh: {d['age']}\n"
        f"📚 Fan: {d['subject']}\n"
        f"💻 Dars: {d['lesson']}\n"
        f"🎯 Maqsad: {d['goal']}\n"
        f"🆔 Telegram ID: {update.effective_user.id}"
    )

    await context.bot.send_message(ADMIN_ID, admin_text)
    await update.message.reply_text(
        "🎉 Rahmat! Ma'lumotlaringiz saqlandi.\n"
        "Administrator tez orada siz bilan bog‘lanadi.",
        reply_markup=student_menu()
    )
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Ro‘yxatdan o‘tish bekor qilindi.",
        reply_markup=student_menu()
    )
    return ConversationHandler.END

# ==============================
# 6. KURSLAR VA BIZ HAQIMIZDA
# ==============================

async def courses(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 MUSTAQIM KURSLARI\n\n"
        "🧪 Kimyo\n🧬 Biologiya\n\n"
        "💻 Jonli onlayn darslar\n🎥 Videodarslar"
    )

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ MUSTAQIM EDUCATION\n\n"
        "Maqsadimiz — o‘quvchilarga sifatli onlayn ta'lim berish.\n"
        "Yo‘nalishlarimiz: Kimyo va Biologiya."
    )

# ==============================
# 7. ADMIN BILAN BOG‘LANISH
# ==============================

async def contact_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Administratorga yubormoqchi bo‘lgan xabaringizni yozing:"
    )
    return CONTACT_MESSAGE

async def contact_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await context.bot.send_message(
        ADMIN_ID,
        "📩 O‘QUVCHIDAN XABAR\n\n"
        f"👤 {user.full_name}\n"
        f"🆔 Telegram ID: {user.id}\n\n"
        f"Xabar: {update.message.text}"
    )
    await update.message.reply_text(
        "Xabaringiz administratorga yuborildi.",
        reply_markup=student_menu()
    )
    return ConversationHandler.END

# ==============================
# 8. ADMIN PANEL
# ==============================

async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text(
            "Bu bo‘lim faqat administrator uchun."
        )
        return

    await update.message.reply_text(
        "⚙️ MUSTAQIM ADMIN PANEL\n\nBo‘limni tanlang:",
        reply_markup=admin_menu()
    )

async def admin_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query

    if q.from_user.id != ADMIN_ID:
        await q.answer("Ruxsat yo‘q!", show_alert=True)
        return

    await q.answer()
    action = q.data

    if action in ("students", "new"):
        conn = db()
        cur = conn.cursor()

        if action == "students":
            cur.execute("""
                SELECT id, name, phone, subject, created_at
                FROM students ORDER BY id DESC LIMIT 20
            """)
            title = "👥 OXIRGI 20 NAFAR O‘QUVCHI"
        else:
            cur.execute("""
                SELECT id, name, phone, subject, created_at
                FROM students
                WHERE datetime(created_at) >= datetime('now', '-7 days')
                ORDER BY id DESC
            """)
            title = "🆕 SO‘NGGI 7 KUNDAGI ARIZALAR"

        rows = cur.fetchall()
        conn.close()

        if not rows:
            await q.message.reply_text(title + "\n\nHozircha ma'lumot yo‘q.")
            return

        await q.message.reply_text(title)
        for row in rows:
            await q.message.reply_text(
                f"🗂 ID: {row[0]}\n"
                f"👤 {row[1]}\n"
                f"📱 {row[2]}\n"
                f"📚 {row[3]}\n"
                f"📅 {row[4]}"
            )

    elif action == "stats":
        conn = db()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM students")
        total = cur.fetchone()[0]

        cur.execute("""
            SELECT subject, COUNT(*) FROM students GROUP BY subject
        """)
        subjects = cur.fetchall()

        cur.execute("""
            SELECT lesson, COUNT(*) FROM students GROUP BY lesson
        """)
        lessons = cur.fetchall()

        cur.execute("""
            SELECT COUNT(*) FROM students
            WHERE date(created_at) = date('now')
        """)
        today = cur.fetchone()[0]

        cur.execute("""
            SELECT COUNT(*) FROM students
            WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')
        """)
        month = cur.fetchone()[0]

        conn.close()

        text = (
            "📊 MUSTAQIM STATISTIKASI\n\n"
            f"👥 Jami o‘quvchilar: {total}\n"
            f"📅 Bugungi arizalar: {today}\n"
            f"🗓 Shu oydagi arizalar: {month}\n\n"
            "📚 FANLAR:\n"
        )
        for name, count in subjects:
            text += f"• {name}: {count}\n"

        text += "\n💻 DARSLAR:\n"
        for name, count in lessons:
            text += f"• {name}: {count}\n"

        await q.message.reply_text(text)

    elif action == "search":
        context.user_data["admin_search"] = True
        await q.message.reply_text(
            "O‘quvchining ism-familiyasi yoki telefon raqamini yuboring:"
        )

    elif action == "courses":
        await q.message.reply_text(
            "📚 Kurslar: Kimyo va Biologiya.\n"
            "Kurslarni boshqarish imkoniyatini keyingi bosqichda kengaytiramiz."
        )

    elif action == "messages":
        await q.message.reply_text(
            "💬 O‘quvchiga javob berish uchun uning sizga kelgan "
            "xabari ustiga Reply qilib javob yozing."
        )

    await q.message.reply_text("⚙️ Admin panel:", reply_markup=admin_menu())

# ==============================
# 9. ADMIN QIDIRUVI VA JAVOBI
# ==============================

async def admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    if context.user_data.get("admin_search"):
        term = update.message.text.strip()
        conn = db()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, telegram_id, name, phone, age, subject, lesson, goal, created_at
            FROM students
            WHERE name LIKE ? OR phone LIKE ?
            ORDER BY id DESC LIMIT 10
        """, (f"%{term}%", f"%{term}%"))
        rows = cur.fetchall()
        conn.close()
        context.user_data["admin_search"] = False

        if not rows:
            await update.message.reply_text("O‘quvchi topilmadi.")
        else:
            for s in rows:
                await update.message.reply_text(
                    f"🗂 Baza ID: {s[0]}\n"
                    f"👤 Ism: {s[2]}\n"
                    f"📱 Telefon: {s[3]}\n"
                    f"🎂 Yosh: {s[4]}\n"
                    f"📚 Fan: {s[5]}\n"
                    f"💻 Dars: {s[6]}\n"
                    f"🎯 Maqsad: {s[7]}\n"
                    f"🆔 Telegram ID: {s[1]}\n"
                    f"📅 Sana: {s[8]}"
                )
        return

    if update.message.reply_to_message:
        original = update.message.reply_to_message.text or ""
        match = re.search(r"Telegram ID:\s*(\d+)", original)

        if match:
            student_id = int(match.group(1))
            await context.bot.send_message(
                student_id,
                "📩 Mustaqim Education administratoridan xabar:\n\n"
                + update.message.text
            )
            await update.message.reply_text("✅ Javob o‘quvchiga yuborildi!")
        else:
            await update.message.reply_text(
                "O‘quvchi Telegram ID topilmadi. Ariza xabariga Reply qiling."
            )

# ==============================
# 10. BOTNI ISHGA TUSHIRISH
# ==============================

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    registration = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex("^📝 Ro‘yxatdan o‘tish$"), reg_start),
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

    contact_conversation = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex("^👨‍💻 Administrator$"), contact_start)
        ],
        states={
            CONTACT_MESSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, contact_send)
            ]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_start))
    app.add_handler(registration)
    app.add_handler(contact_conversation)
    app.add_handler(CallbackQueryHandler(admin_buttons))
    app.add_handler(MessageHandler(filters.Regex("^📚 Kurslarimiz$"), courses))
    app.add_handler(MessageHandler(filters.Regex("^ℹ️ Biz haqimizda$"), about))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, admin_text),
        group=1
    )

    print("MUSTAQIM EDUCATION BOT ISHGA TUSHDI!")
    app.run_polling()

if __name__ == "__main__":
    main()
