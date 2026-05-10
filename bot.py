import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.client.session.aiohttp import AiohttpSession

# ====================================================================
# 🔔 ЗАПОЛНИТЕ ЭТИ ДАННЫЕ СВОИМИ ЗНАЧЕНИЯМИ:
TOKEN = "8703056205:AAFBlmQm1dRJQ1XmxK7wKo_U1DeEZRRfUBI"
ADMIN_ID = 1910991156  # Сюда вставь свой числовой ID (из @userinfobot)
# ====================================================================

# 🛠 НАСТРОЙКА ДЛЯ БЕСПЛАТНОГО ТАРИФА PYTHONANYWHERE
# Подключаем официальный прокси хостинга, чтобы обойти блокировку сети
session = AiohttpSession(proxy="http://proxy.server:3128")

bot = Bot(token=TOKEN, session=session)
dp = Dispatcher()

# Хранилище временных данных (для админки)
user_data_db = {}

# Состояния шагов для исполнителя
class OrderSteps(StatesGroup):
    wait_screenshot_1 = State()  # Ожидание скрина профиля
    wait_review_text = State()   # Ожидание текста отзыва
    wait_screenshot_2 = State()  # Ожидание скрина публикации

# --- МЕХАНИКА 1: СТАРТ И ПРОВЕРКА АККАУНТА ---
@dp.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 **Привет! Добро пожаловать в команду.**\nМы платим за публикацию честных отзывов на платформе Авито.\n\n"
        "💰 **Оплата:** 250 рублей за один успешно прошедший модерацию отзыв.\n\n"
        "📸 **Шаг 1 из 4: Проверка аккаунта**\n"
        "Чтобы получить первое задание, пришлите сюда **скриншот вашего профиля** на Авито. "
        "Нам важно увидеть, что аккаунт живой. Пустые профили к работе не допускаются."
    )
    await state.set_state(OrderSteps.wait_screenshot_1)

# Прием скриншота аккаунта и отправка админу
@dp.message(OrderSteps.wait_screenshot_1, F.photo)
async def get_screenshot_1(message: Message, state: FSMContext):
    user_id = message.from_user.id
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {user_id}"
    
    await message.answer("✅ Скриншот получен и отправлен менеджеру на проверку! Ожидайте уведомления.")
    
    # Кнопки для админа (Одобрить / Отклонить)
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Одобрить аккаунт", callback_data=f"step1_ok_{user_id}")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"step1_bad_{user_id}")]
    ])
    
    await bot.send_message(ADMIN_ID, f"🔔 **Новая заявка на проверку аккаунта!**\nОт: {username}")
    await bot.send_photo(ADMIN_ID, photo=message.photo[-1].file_id, reply_markup=inline_kb)

# Обработка решения админа по аккаунту
@dp.callback_query(F.data.startswith("step1_"))
async def handle_step1_decision(callback: CallbackQuery):
    action = callback.data.split("_")[1]
    target_user_id = int(callback.data.split("_")[2])
    
    user_state = dp.fsm.resolve_context(bot, target_user_id, target_user_id)
    
    if action == "ok":
        await callback.message.edit_caption(caption="🟢 Вы одобрили этот аккаунт. Пользователю выслано ТЗ.")
        await bot.send_message(
            target_user_id,
            "🎉 **Ваш профиль успешно одобрен!**\n\n"
            "📝 **Шаг 2 из 4: Написание текста**\n"
            "Напишите текст отзыва (3–5 предложений) о компании. Опишите вежливый персонал, быструю доставку или хорошую цену.\n\n"
            "🛑 **ВАЖНО:** Ничего не публикуйте на Авито! Пришлите текст сначала сюда на проверку."
        )
        await user_state.set_state(OrderSteps.wait_review_text)
    else:
        await callback.message.edit_caption(caption="🔴 Вы отклонили этот аккаунт.")
        await bot.send_message(target_user_id, "❌ К сожалению, ваш аккаунт не подходит для выполнения этого задания.")
        await user_state.clear()
    await callback.answer()

# --- МЕХАНИКА 2: СОГЛАСОВАНИЕ ТЕКСТА ---
@dp.message(OrderSteps.wait_review_text, F.text)
async def get_review_text(message: Message, state: FSMContext):
    user_id = message.from_user.id
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {user_id}"
    
    # Сохраняем текст, чтобы админ его видел
    user_data_db[user_id] = message.text
    
    await message.answer("⏳ Текст отправлен на согласование заказчику. Скоро вернемся с ответом!")
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Утвердить текст", callback_data=f"step2_ok_{user_id}")],
        [InlineKeyboardButton(text="❌ Отклонить / Переделать", callback_data=f"step2_bad_{user_id}")]
    ])
    
    await bot.send_message(
        ADMIN_ID, 
        f"✍️ **Текст отзыва на согласование!**\nОт: {username}\n\nТекст:\n`{message.text}`",
        reply_markup=inline_kb
    )

# Обработка решения админа по тексту
@dp.callback_query(F.data.startswith("step2_"))
async def handle_step2_decision(callback: CallbackQuery):
    action = callback.data.split("_")[1]
    target_user_id = int(callback.data.split("_")[2])
    
    user_state = dp.fsm.resolve_context(bot, target_user_id, target_user_id)
    
    if action == "ok":
        await callback.message.edit_text(text=f"🟢 Текст пользователя {target_user_id} утвержден.")
        await bot.send_message(
            target_user_id,
            "🚀 **Текст утвержден, можно публиковать!**\n\n"
            "📋 **Шаг 3 из 4: Инструкция по публикации**\n"
            "1. Не переходите по прямым ссылкам.\n"
            "2. Зайдите на Авито, вбейте название компании вручную в поиск, побудьте на странице 1 минуту.\n"
            "3. Опубликуйте наш согласованный текст.\n\n"
            "📸 После публикации сделайте **скриншот опубликованного отзыва** (или страницы, где написано 'Отзыв на модерации') и пришлите его сюда."
        )
        await user_state.set_state(OrderSteps.wait_screenshot_2)
    else:
        await callback.message.edit_text(text=f"🔴 Текст пользователя {target_user_id} отклонен.")
        await bot.send_message(target_user_id, "❌ Текст не подходит. Пожалуйста, перепишите отзыв более естественно и пришлите заново.")
    await callback.answer()

# --- МЕХАНИКА 3: ПРИЕМ ОТЧЕТА И ВЫПЛАТА ---
@dp.message(OrderSteps.wait_screenshot_2, F.photo)
async def get_screenshot_2(message: Message, state: FSMContext):
    user_id = message.from_user.id
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {user_id}"
    
    await message.answer(
        "🎉 **Отчет успешно принят и зафиксирован!**\n\n"
        "⏳ Модерация отзыва алгоритмами Авито занимает от 2 до 4 дней. "
        "Как только отзыв появится в открытом доступе для всех, статус вашего задания обновится, "
        "и бот попросит у вас реквизиты для выплаты 250 рублей. Спасибо!"
    )
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Отзыв прошел (Запросить реквизиты)", callback_data=f"pay_start_{user_id}")],
        [InlineKeyboardButton(text="❌ Отзыв забанен / Слился", callback_data=f"pay_reject_{user_id}")]
    ])
    
    await bot.send_message(ADMIN_ID, f"✅ **Финальный отчет на проверку!**\nОт исполнителя: {username}\nПроверьте Авито через 3 дня.")
    await bot.send_photo(ADMIN_ID, photo=message.photo[-1].file_id, reply_markup=inline_kb)
    await state.clear()

# Кнопки выплаты в админке
@dp.callback_query(F.data.startswith("pay_"))
async def handle_payout(callback: CallbackQuery):
    action = callback.data.split("_")[1]
    target_user_id = int(callback.data.split("_")[2])
    
    if action == "start":
        await callback.message.edit_caption(caption="💸 Вы подтвердили прохождение отзыва. У пользователя запрошены реквизиты.")
        await bot.send_message(
            target_user_id,
            "🥳 **Ура! Ваш отзыв успешно прошел модерацию на Авито!**\n\n"
            "💵 Пожалуйста, пришлите в ответном сообщении **номер вашей карты или телефона с указанием банка (СБП)** для выплаты 250 рублей."
        )
    else:
        await callback.message.edit_caption(caption="🛑 Задание отклонено (отзыв забанен модерацией сайта).")
        await bot.send_message(target_user_id, "⛔ К сожалению, ваш отзыв был удален модерацией Авито и не попал в открытый доступ. Задание не засчитано.")
    await callback.answer()

# Запуск бота
async def main():
    print("🚀 Бот для отзывов успешно запущен в облаке!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
