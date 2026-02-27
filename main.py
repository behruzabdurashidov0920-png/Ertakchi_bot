import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from mistralai import Mistral
import edge_tts   # ✅ YANGI

# ================= LOAD ENV =================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

client = Mistral(api_key=MISTRAL_API_KEY)

# ================= FSM =================
class StoryState(StatesGroup):
    waiting_for_name = State()
    choosing_menu = State()

# ================= START =================
@dp.message(Command("start"))
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    username = message.from_user.username or message.from_user.first_name
    await message.answer(
        f"Assalomu alaykum @{username} 👋\n\nFarzandingizni ismini kiriting:"
    )
    await state.set_state(StoryState.waiting_for_name)

# ================= NAME =================
@dp.message(StoryState.waiting_for_name)
async def get_name(message: Message, state: FSMContext):
    await state.update_data(child_name=message.text)

    kb = InlineKeyboardBuilder()
    kb.button(text="📅 Yoshini tanlash", callback_data="choose_age")
    kb.button(text="⭐ Qiziqishlarni tanlash", callback_data="choose_interest")
    kb.adjust(1)

    await message.answer(
        f"Rahmat! *{message.text}* haqida ma'lumotlarni to'ldiramiz:",
        reply_markup=kb.as_markup(),
        parse_mode="Markdown"
    )
    await state.set_state(StoryState.choosing_menu)

# ================= AGE MENU =================
@dp.callback_query(F.data == "choose_age")
async def choose_age(callback: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="4-7 yosh", callback_data="age_4_7")
    kb.button(text="7-10 yosh", callback_data="age_7_10")
    kb.button(text="⬅ Ortga", callback_data="back_main")
    kb.adjust(1)

    await callback.message.edit_text(
        "Farzandingiz necha yoshda?",
        reply_markup=kb.as_markup()
    )

# ================= SAVE AGE =================
@dp.callback_query(F.data.startswith("age_"))
async def save_age(callback: CallbackQuery, state: FSMContext):
    await state.update_data(age=callback.data)
    await callback.answer("Yosh saqlandi ✅")
    await back_main(callback)

# ================= INTEREST MENU =================
@dp.callback_query(F.data == "choose_interest")
async def choose_interest(callback: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="🦖 Dinozavrlar", callback_data="interest_dino")
    kb.button(text="🚀 Kosmonavtlar", callback_data="interest_space")
    kb.button(text="🤖 Robotlar", callback_data="interest_robot")
    kb.button(text="⬅ Ortga", callback_data="back_main")
    kb.adjust(1)

    await callback.message.edit_text(
        "Qiziqishni tanlang:",
        reply_markup=kb.as_markup()
    )

# ================= GENERATE STORY =================
async def generate_story(name, age_code, interest):
    age_text = "4-7 yoshli" if age_code == "age_4_7" else "7-10 yoshli"
    style = "Sodda va sehrli" if age_code == "age_4_7" else "Mantiqli va sarguzashtli"

    prompt = f"""
    {age_text} bola uchun o'zbek tilida ertak yoz.
    Bola ismi: {name}
    Mavzu: {interest}.
    Uslub: {style}.
    Talablar: Ism 4-5 marta ishlatilsin, oxirida tarbiyaviy xulosa bo'lsin.
    """

    chat_response = await client.chat.complete_async(
        model="mistral-small-latest",
        messages=[
            {"role": "system", "content": "Sen professional bolalar ertakchisisan. Faqat o'zbek tilida yoz."},
            {"role": "user", "content": prompt}
        ]
    )

    return chat_response.choices[0].message.content

# ================= TEXT TO SPEECH (UZBEK) =================
async def text_to_voice(text, filename="story.mp3"):
    communicate = edge_tts.Communicate(
        text=text,
        voice="uz-UZ-SardorNeural"   # Erkak ovoz
    )
    await communicate.save(filename)
    return filename

# ================= HANDLE INTEREST =================
@dp.callback_query(F.data.startswith("interest_"))
async def handle_interest(callback: CallbackQuery, state: FSMContext):
    try:
        data = await state.get_data()

        if "age" not in data:
            await callback.answer("Avval yoshni tanlang! ⚠️", show_alert=True)
            return

        child_name = data["child_name"]
        age_code = data["age"]

        interest_map = {
            "interest_dino": "Dinozavrlar",
            "interest_space": "Kosmonavtlar",
            "interest_robot": "Robotlar"
        }

        interest = interest_map[callback.data]

        msg = await callback.message.edit_text("✨ Ertak yozilmoqda...")

        story = await generate_story(child_name, age_code, interest)

        await msg.edit_text("🎙 Ovozlashtirilmoqda...")

        audio_path = await text_to_voice(story)

        voice = FSInputFile(audio_path)

        await callback.message.answer_voice(
            voice=voice,
            caption=f"📖 *{child_name}* uchun ertak tayyor!\n\n{story[:800]}",
            parse_mode="Markdown"
        )

        if os.path.exists(audio_path):
            os.remove(audio_path)

        kb = InlineKeyboardBuilder()
        kb.button(text="Yana ertak eshitish 🔁", callback_data="back_main")

        await callback.message.answer(
            "Yana biror nima yozaymi?",
            reply_markup=kb.as_markup()
        )

    except Exception as e:
        await callback.message.answer(f"❌ Xatolik: {e}")
        print("XATO:", e)

# ================= BACK =================
@dp.callback_query(F.data == "back_main")
async def back_main(callback: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="📅 Farzandingiz necha yoshda?", callback_data="choose_age")
    kb.button(text="⭐ Qiziqishlari", callback_data="choose_interest")
    kb.adjust(1)

    await callback.message.edit_text(
        "Menyudan birini tanlang:",
        reply_markup=kb.as_markup()
    )

# ================= RUN =================
async def main():
    print("Bot ishga tushdi 🚀")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
