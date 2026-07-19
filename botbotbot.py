import asyncio
import sys
import sqlite3
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
from telegram import ReplyKeyboardMarkup, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ChatMemberHandler,
    ContextTypes,
    filters,
)
from telegram.error import TelegramError

# 🔐 ASOSIY SOZLAMALAR
TOKEN = "1894299725:AAGKoXUOw8UpI8vgrEbDHiaGnBOmtx9HGQM"
SUPER_ADMIN_ID = 1880978267

DB_NAME = "kinobot_baza.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS kinolar (kod TEXT PRIMARY KEY, file_id TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS adminlar (user_id INTEGER PRIMARY KEY)")
    cursor.execute("CREATE TABLE IF NOT EXISTS kanallar (chat_id TEXT PRIMARY KEY)")
    cursor.execute("CREATE TABLE IF NOT EXISTS foydalanuvchilar (user_id INTEGER PRIMARY KEY)")
    cursor.execute("INSERT OR IGNORE INTO adminlar (user_id) VALUES (?)", (SUPER_ADMIN_ID,))
    conn.commit()
    conn.close()

init_db()

# --- BAZA FUNKSIYALARI ---
def get_admins():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM adminlar")
    admins = [row[0] for row in cursor.fetchall()]
    conn.close()
    return admins

def is_admin(user_id):
    return user_id in get_admins()

def get_channels():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM kanallar")
    channels = [row[0] for row in cursor.fetchall()]
    conn.close()
    return channels

def get_users():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM foydalanuvchilar")
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

def add_user(user_id):
    conn = sqlite3.connect(DB_NAME)
    conn.cursor().execute("INSERT OR IGNORE INTO foydalanuvchilar (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

# --- MENYULAR ---
def get_admin_main_keyboard():
    return ReplyKeyboardMarkup([
        ["🎬 Kino Boshqaruvi", "📢 Obuna Boshqaruvi"],
        ["👨‍💼 Adminlar Boshqaruvi", "🚀 Xabar Yo'llash"],
        ["📊 Statistika"]
    ], resize_keyboard=True)

def get_kino_menu():
    return ReplyKeyboardMarkup([["➕ Kino Qo'shish", "❌ Kino O'chirish"], ["⬅️ Bosh Menyu"]], resize_keyboard=True)

def get_obuna_menu():
    return ReplyKeyboardMarkup([["➕ Kanal Qo'shish", "❌ Kanal O'chirish"], ["📋 Kanallar Ro'yxati", "⬅️ Bosh Menyu"]], resize_keyboard=True)

def get_admin_manage_menu():
    return ReplyKeyboardMarkup([["➕ Yangi Admin", "❌ Adminni O'chirish"], ["📋 Adminlar Ro'yxati", "⬅️ Bosh Menyu"]], resize_keyboard=True)

# --- OBUNA TEKSHIRUVCHI ---
async def check_subscription(user_id: int, bot) -> list:
    not_subscribed = []
    channels = get_channels()
    for channel in channels:
        try:
            member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status in ['left', 'kicked']:
                not_subscribed.append(channel)
        except TelegramError:
            not_subscribed.append(channel)
    return not_subscribed

# --- KANAL HODISALARI ---
async def chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = update.chat_member
    if not result or not result.from_user:
        return

    user = result.from_user
    chat_title = result.chat.title
    old_status = result.old_chat_member.status
    new_status = result.new_chat_member.status

    if old_status in ['left', 'kicked'] and new_status in ['member', 'administrator', 'creator']:
        try:
            await context.bot.send_message(chat_id=user.id, text=f"🎉 Xush kelibsiz! **{chat_title}** kanaliga muvaffaqiyatli qo'shildingiz.", parse_mode="Markdown")
        except TelegramError:
            pass

    elif old_status in ['member', 'administrator', 'creator'] and new_status in ['left', 'kicked']:
        try:
            await context.bot.send_message(chat_id=user.id, text=f"⚠️ Siz **{chat_title}** kanalidan chiqib ketdingiz! Botdan qayta foydalanish uchun kanalga qayta a'zo bo'ling.", parse_mode="Markdown")
        except TelegramError:
            pass

# --- BOT LOGIKASI ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user:
        return
    user_id = update.effective_user.id
    add_user(user_id)
    
    if is_admin(user_id):
        await update.message.reply_text("👋 Salom Admin! Boshqaruv paneliga xush kelibsiz.", reply_markup=get_admin_main_keyboard())
        return

    not_subbed = await check_subscription(user_id, context.bot)
    if not_subbed:
        inline_buttons = []
        for ch in not_subbed:
            inline_buttons.append([InlineKeyboardButton(f"📢 Kanalga a'zo bo'lish", url=f"https://t.me/{ch.replace('@','')}")])
        inline_buttons.append([InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub")])
        
        await update.message.reply_text(
            "⚠️ **Botdan foydalanish uchun quyidagi kanallarga a'zo bo'lishingiz majburiy!**",
            reply_markup=InlineKeyboardMarkup(inline_buttons),
            parse_mode="Markdown"
        )
        return

    await update.message.reply_text("🍿 Kinoni ko'rish uchun uning **kodini** yuboring:")

async def inline_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query or not query.from_user:
        return
    await query.answer()
    user_id = query.from_user.id
    
    if query.data == "check_sub":
        not_subbed = await check_subscription(user_id, context.bot)
        if not_subbed:
            await query.message.reply_text("❌ Hamma kanallarga a'zo bo'lmadingiz! Iltimos, qaytadan urinib ko'ring.")
        else:
            await query.edit_message_text("✅ Rahmat! Kanallar tekshirildi.")
            await query.message.reply_text("🍿 Marhamat, endi kino **kodini** yuborishingiz mumkin:")

async def matnli_xabarlar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message or not update.message.text:
        return
    user_id = update.effective_user.id
    text = update.message.text.strip()
    add_user(user_id)
    
    if is_admin(user_id):
        if text == "🎬 Kino Boshqaruvi":
            await update.message.reply_text("🎬 Kino sozlamalari bo'limi:", reply_markup=get_kino_menu())
            return
        elif text == "📢 Obuna Boshqaruvi":
            await update.message.reply_text("📢 Majburiy obuna sozlamalari:", reply_markup=get_obuna_menu())
            return
        elif text == "👨‍💼 Adminlar Boshqaruvi":
            await update.message.reply_text("👨‍💼 Adminlarni boshqarish:", reply_markup=get_admin_manage_menu())
            return
        elif text == "🚀 Xabar Yo'llash":
            context.user_data['admin_holat'] = 'xabar_tarqatish'
            await update.message.reply_text("📝 Hamma foydalanuvchilarga yubormoqchi bo'lgan xabaringizni yuboring:")
            return
        elif text == "⬅️ Bosh Menyu":
            context.user_data.clear()
            await update.message.reply_text("Asosiy panel:", reply_markup=get_admin_main_keyboard())
            return
        elif text == "➕ Kino Qo'shish":
            context.user_data['kino_holat'] = 'qoshish'
            await update.message.reply_text("Menga videoni yuklang va uning **caption (izoh)** qismiga kino kodini yozing:")
            return
        elif text == "❌ Kino O'chirish":
            context.user_data['kino_holat'] = 'ochirish'
            await update.message.reply_text("O'chirmoqchi bo'lgan kino kodini yuboring:")
            return
        elif text == "➕ Kanal Qo'shish":
            context.user_data['obuna_holat'] = 'qoshish'
            await update.message.reply_text("Qo'shmoqchi bo'lgan kanalingiz usernamesini yuboring (Masalan: `@kanal_nomi`):")
            return
        elif text == "❌ Kanal O'chirish":
            context.user_data['obuna_holat'] = 'ochirish'
            await update.message.reply_text("O'chirmoqchi bo'lgan kanal usernamesini yuboring:")
            return
        elif text == "📋 Kanallar Ro'yxati":
            ch_list = get_channels()
            txt = "📋 **Majburiy obunadagi kanallar:**\n\n" + "\n".join(ch_list) if ch_list else "Kanallar qo'shilmagan."
            await update.message.reply_text(txt)
            return
        elif text == "➕ Yangi Admin":
            context.user_data['admin_holat'] = 'qoshish'
            await update.message.reply_text("Yangi adminning Telegram **ID raqamini** yuboring:")
            return
        elif text == "❌ Adminni O'chirish":
            context.user_data['admin_holat'] = 'ochirish'
            await update.message.reply_text("O'chiriladigan adminning **ID raqamini** yuboring:")
            return
        elif text == "📋 Adminlar Ro'yxati":
            adm_list = [str(a) for a in get_admins()]
            await update.message.reply_text("📋 **Adminlar ID ro'yxati:**\n\n" + "\n".join(adm_list))
            return
        elif text == "📊 Statistika":
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM kinolar")
            kinolar_soni = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM foydalanuvchilar")
            odam_soni = c.fetchone()[0]
            conn.close()
            await update.message.reply_text(f"📊 **Bot Statistikasi:**\n\n👥 Jami foydalanuvchilar: {odam_soni} ta\n🎬 Jami kinolar: {kinolar_soni} ta")
            return

        # INPUTLARNI QABUL QILISH
        if context.user_data.get('admin_holat') == 'qoshish':
            try:
                new_id = int(text)
                conn = sqlite3.connect(DB_NAME)
                conn.cursor().execute("INSERT OR IGNORE INTO adminlar (user_id) VALUES (?)", (new_id,))
                conn.commit()
                conn.close()
                await update.message.reply_text(f"✅ ID: {new_id} muvaffaqiyatli admin qilindi!")
            except ValueError:
                await update.message.reply_text("❌ ID faqat raqamlardan iborat bo'lishi kerak!")
            context.user_data['admin_holat'] = None
            return
            
        elif context.user_data.get('admin_holat') == 'ochirish':
            try:
                del_id = int(text)
                if del_id == SUPER_ADMIN_ID:
                    await update.message.reply_text("🛑 O'zingizni adminlikdan o'chira olmaysiz!")
                else:
                    conn = sqlite3.connect(DB_NAME)
                    conn.cursor().execute("DELETE FROM adminlar WHERE user_id = ?", (del_id,))
                    conn.commit()
                    conn.close()
                    await update.message.reply_text(f"❌ Admin (ID: {del_id}) o'chirildi!")
            except ValueError:
                await update.message.reply_text("❌ Xato ID kiritildi.")
            context.user_data['admin_holat'] = None
            return

        elif context.user_data.get('obuna_holat') == 'qoshish':
            ch_name = text
            if not ch_name.startswith("@"):
                ch_name = "@" + ch_name
            conn = sqlite3.connect(DB_NAME)
            conn.cursor().execute("INSERT OR IGNORE INTO kanallar (chat_id) VALUES (?)", (ch_name,))
            conn.commit()
            conn.close()
            await update.message.reply_text(f"✅ {ch_name} majburiy obunaga qo'shildi!\n⚠️ Eslatma: Bot ushbu kanalda admin bo'lishi shart!")
            context.user_data['obuna_holat'] = None
            return

        elif context.user_data.get('obuna_holat') == 'ochirish':
            ch_name = text
            if not ch_name.startswith("@"):
                ch_name = "@" + ch_name
            conn = sqlite3.connect(DB_NAME)
            conn.cursor().execute("DELETE FROM kanallar WHERE chat_id = ?", (ch_name,))
            conn.commit()
            conn.close()
            await update.message.reply_text(f"❌ {ch_name} majburiy obunadan olib tashlandi.")
            context.user_data['obuna_holat'] = None
            return

        elif context.user_data.get('kino_holat') == 'ochirish':
            k_kod = text
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT * FROM kinolar WHERE kod = ?", (k_kod,))
            if c.fetchone():
                c.execute("DELETE FROM kinolar WHERE kod = ?", (k_kod,))
                conn.commit()
                await update.message.reply_text(f"❌ Kod: `{k_kod}` bo'lgan kino bazadan o'chirildi.")
            else:
                await update.message.reply_text("⚠ Bunday kodli kino topilmadi.")
            conn.close()
            context.user_data['kino_holat'] = None
            return

        elif context.user_data.get('admin_holat') == 'xabar_tarqatish':
            users = get_users()
            yuborildi = 0
            await update.message.reply_text("⏳ Xabar tarqatilmoqda, iltimos kuting...")
            for u_id in users:
                try:
                    await context.bot.send_message(chat_id=u_id, text=text)
                    yuborildi += 1
                    await asyncio.sleep(0.05)
                except TelegramError:
                    pass
            await update.message.reply_text(f"🚀 Xabar jami {yuborildi} ta foydalanuvchiga muvaffaqiyatli yetkazildi!")
            context.user_data['admin_holat'] = None
            return

    if is_admin(user_id) and text in ["🎬 Kino Boshqaruvi", "📢 Obuna Boshqaruvi", "👨‍💼 Adminlar Boshqaruvi", "⬅️ Bosh Menyu", "🚀 Xabar Yo'llash"]:
        return

    # --- KINO QIDIRISH ---
    not_subbed = await check_subscription(user_id, context.bot)
    if not_subbed:
        inline_buttons = []
        for ch in not_subbed:
            inline_buttons.append([InlineKeyboardButton(f"📢 Kanalga a'zo bo'lish", url=f"https://t.me/{ch.replace('@','')}")])
        inline_buttons.append([InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub")])
        await update.message.reply_text("⚠️ **Kino olishdan oldin barcha majburiy kanallarga a'zo bo'lishingiz shart!**", reply_markup=InlineKeyboardMarkup(inline_buttons))
        return

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT file_id FROM kinolar WHERE kod = ?", (text,))
    row = c.fetchone()
    conn.close()
    
    if row:
        await update.message.reply_text("🍿 Kino topildi! Yuklanmoqda...")
        file_id = row[0]
        try:
            await update.message.reply_video(video=file_id, caption=f"🎬 Kod: {text}\n\nYoqimli tomosha!")
        except Exception:
            await update.message.reply_document(document=file_id, caption=f"🎬 Kod: {text}\n\nYoqimli tomosha!")
    else:
        await update.message.reply_text("😔 Bu kod bilan hech qanday kino topilmadi.")

# --- MULTIMEDIA HANDLERI ---
async def multimedia_qabul_qilish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user:
        return
    user_id = update.effective_user.id
    add_user(user_id)
    
    if not is_admin(user_id):
        return

    if context.user_data.get('kino_holat') == 'qoshish':
        video = update.message.video or update.message.document
        kino_kodi = update.message.caption
        if video and kino_kodi:
            kino_kodi = kino_kodi.strip()
            conn = sqlite3.connect(DB_NAME)
            conn.cursor().execute("INSERT OR REPLACE INTO kinolar (kod, file_id) VALUES (?, ?)", (kino_kodi, video.file_id))
            conn.commit()
            conn.close()
            context.user_data['kino_holat'] = None
            await update.message.reply_text(f"✅ Kino yuklandi yoki yangilandi!\n🔑 Kod: `{kino_kodi}`")
        else:
            await update.message.reply_text("❌ Xato! Videoni izohiga kodini yozib qayta yuboring.")
        return

    elif context.user_data.get('admin_holat') == 'xabar_tarqatish':
        users = get_users()
        yuborildi = 0
        await update.message.reply_text("⏳ Multimedia xabari tarqatilmoqda...")
        for u_id in users:
            try:
                await context.bot.copy_message(chat_id=u_id, from_chat_id=update.message.chat_id, message_id=update.message.message_id)
                yuborildi += 1
                await asyncio.sleep(0.05)
            except TelegramError:
                pass
        await update.message.reply_text(f"🚀 Xabar jami {yuborildi} ta foydalanuvchiga muvaffaqiyatli yetkazildi!")
        context.user_data['admin_holat'] = None

# --- RENDER UCHUN REKLAMA/PING PORTI (WEB SERVER) ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Bot ishlayapti!")

def run_health_server():
    port = int(os.getenv("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def main():
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
    # Render'da "No open ports detected" xatosini yo'qotish uchun fon rejimida kichik server yoqamiz
    threading.Thread(target=run_health_server, daemon=True).start()
        
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(ChatMemberHandler(chat_member_update, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(ChatMemberHandler(chat_member_update, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO | filters.Document.ALL, multimedia_qabul_qilish))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, matnli_xabarlar))
    app.add_handler(CallbackQueryHandler(inline_callback))

    print("✅ Bot muvaffaqiyatli ishga tushdi...")
    app.run_polling(close_loop=False, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
