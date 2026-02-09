import asyncio
import uuid
import time
import aiosqlite

from aiogram import Bot, Dispatcher, types, F
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

import os

TOKEN = os.getenv("TOKEN")
SECRET_WORD = "схэбби"
SPAM_LIMIT = 30  # секунд

from aiogram.client.default import DefaultBotProperties

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())

DB = "anon.db"
last_send = {}


# ---------- FSM ----------
class SendAnon(StatesGroup):
    waiting_text = State()


# ---------- БД ----------
async def init_db():
    async with aiosqlite.connect(DB) as db:
        # Check if column exists
        cur = await db.execute("PRAGMA table_info(messages)")
        columns = [row[1] for row in await cur.fetchall()]
        if "sender_username" not in columns:
            await db.execute("ALTER TABLE messages ADD COLUMN sender_username TEXT")
        
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY,
            link_id TEXT
        )
        """)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER,
            sender_id INTEGER,
            sender_username TEXT,
            text TEXT,
            time INTEGER
        )
        """)
        await db.commit()


async def get_or_create_link(user_id):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT link_id FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()

        if row:
            return row[0]

        link = str(uuid.uuid4())[:8]
        await db.execute("INSERT INTO users VALUES (?,?)", (user_id, link))
        await db.commit()
        return link


async def get_owner(link_id):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE link_id=?", (link_id,))
        row = await cur.fetchone()
        return row[0] if row else None


# ---------- Кнопки ----------
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Моя ссылка", callback_data="link")],
        [InlineKeyboardButton(text="📩 Последние сообщения", callback_data="last")],
        [InlineKeyboardButton(text="❓ Помощь", callback_data="help")]
    ])


# ---------- /start ----------
@dp.message(CommandStart())
async def start(message: types.Message, state: FSMContext):
    args = message.text.split()

    if len(args) > 1:
        owner = await get_owner(args[1])
        if owner:
            await state.update_data(owner=owner)
            await message.answer(
                "✨ <b>Вы перешли по анонимной ссылке!</b>\n\n"
                "Напишите всё, что хотели сказать, и это останется тайной... 🤫",
                parse_mode=ParseMode.HTML
            )
            await state.set_state(SendAnon.waiting_text)
            return

    await message.answer(
        "🌟 <b>Добро пожаловать в мир анонимности!</b>\n\n"
        "Здесь ты можешь получать честные и дерзкие сообщения от своих друзей. 😈\n\n"
        "👇 Нажми на кнопку ниже, чтобы начать!",
        reply_markup=main_menu(),
        parse_mode=ParseMode.HTML
    )


# ---------- отправка ----------
@dp.message(SendAnon.waiting_text)
async def send_anon(message: types.Message, state: FSMContext):
    data = await state.get_data()
    owner = data["owner"]

    # антиспам
    now = time.time()
    if message.from_user.id in last_send:
        if now - last_send[message.from_user.id] < SPAM_LIMIT:
            await message.answer("⏳ Подожди перед следующим сообщением.")
            return

    last_send[message.from_user.id] = now

    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO messages(owner_id, sender_id, sender_username, text, time) VALUES (?,?,?,?,?)",
            (owner, message.from_user.id, message.from_user.username, message.text, int(now))
        )
        await db.commit()

    await bot.send_message(
        owner,  # ID получателя
        f"📬 <b>У вас новое анонимное сообщение!</b>\n\n"
        f"🗨 <i>\"{message.text}\"</i>\n\n",
        parse_mode=ParseMode.HTML
    )
    await message.answer("🚀 <b>Готово!</b> Сообщение улетело анонимно.")
    await state.clear()


# ---------- раскрытие ----------
@dp.message(F.text.lower() == SECRET_WORD)
async def reveal(message: types.Message):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT sender_username, sender_id, text FROM messages WHERE owner_id=? ORDER BY id DESC LIMIT 1",
            (message.from_user.id,)
        )
        row = await cur.fetchone()

    if not row:
        await message.answer("❌ У вас пока нет полученных сообщений.")
        return

    username, sender_id, text = row
    display_name = f"@{username}" if username else f"ID: {sender_id}"

    await message.answer(
        f"🕵️ <b>Раскрытие отправителя:</b>\n\n"
        f"👤 Пользователь: <code>{display_name}</code>\n"
        f"📝 Сообщение: {text}",
        parse_mode=ParseMode.HTML
    )


# ---------- кнопки ----------
@dp.callback_query(F.data == "link")
async def my_link(call: types.CallbackQuery):
    link = await get_or_create_link(call.from_user.id)
    username = (await bot.me()).username

    await call.message.answer(
        f"🎁 <b>Ваша персональная ссылка:</b>\n"
        f"<code>https://t.me/{username}?start={link}</code>\n\n"
        f"Размести её в профиле или отправь друзьям! 🏃‍♂️",
        parse_mode=ParseMode.HTML
    )
    await call.answer()


@dp.callback_query(F.data == "last")
async def last_messages(call: types.CallbackQuery):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT text FROM messages WHERE owner_id=? ORDER BY id DESC LIMIT 5",
            (call.from_user.id,)
        )
        rows = await cur.fetchall()

    if not rows:
        await call.message.answer("📭 Сообщений пока нет.")
    else:
        text = "\n\n".join([f"📩 <i>{r[0]}</i>" for r in rows])
        await call.message.answer(
            f"📥 <b>Последние 5 сообщений:</b>\n\n{text}",
            parse_mode=ParseMode.HTML
        )

    await call.answer()


@dp.callback_query(F.data == "help")
async def help_btn(call: types.CallbackQuery):
    await call.message.answer(
        "📖 <b>Инструкция по применению:</b>\n\n"
        "1️⃣ Получи ссылку в меню\n"
        "2️⃣ Поделись ей с друзьями (в профиле или сторис)\n"
        "3️⃣ Получай анонимные признания прямо сюда!",
        parse_mode=ParseMode.HTML
    )
    await call.answer()


# ---------- запуск ----------
async def main():
    await init_db()
    await dp.start_polling(bot)

asyncio.run(main())
