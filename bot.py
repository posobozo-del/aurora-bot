import logging
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ConversationHandler, ContextTypes, filters
)

# ===== НАСТРОЙКИ =====
TOKEN = "8245614097:AAFt3zlCZJaFCHDQVMBEm8BOjtRQ6sWPZzM"
ADMIN_USERNAME = "kidloap"  # Ваш username без @
# ======================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Состояния диалога заказа
(NICKNAME, COLOR, DESCRIPTION, DETAIL, PAYMENT_SCREENSHOT) = range(5)

# Хранилище заказов: order_id -> данные заказа
orders = {}
order_counter = [0]

# Хранилище: user_id -> chat_id (чтобы отправлять ответы)
user_chats = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главное меню при /start"""
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Заказать PFP 🧚‍♂️", callback_data="order_pfp")],
        [InlineKeyboardButton("Посмотреть цены 💵", callback_data="see_prices")]
    ])

    await update.message.reply_text(
        "🌙 Welcome to Aurora PFP bot! 🌩\n"
        "Чтобы заказать аватарку, выберите один из вариантов ниже. 🌙",
        reply_markup=keyboard
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатий на кнопки главного меню"""
    query = update.callback_query
    await query.answer()

    if query.data == "order_pfp":
        await query.message.reply_text("Какой у вас никнейм? 🔠")
        return NICKNAME

    elif query.data == "see_prices":
        await query.message.reply_text(
            "Цены на PFP 💵:\n\n"
            "LOW 😐 — 15 рублей\n"
            "MEDIUM 🧐 — 30 рублей\n"
            "HIGH 💥 — 40 рублей (скидка 20%! 🌩)\n\n"
            "РЕКВИЗИТЫ ДЛЯ ОПЛАТЫ:\n"
            "5536 9177 5672 3414 Т-Банк."
        )
        return ConversationHandler.END


async def nickname_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем никнейм"""
    context.user_data["nickname"] = update.message.text
    await update.message.reply_text("Выберите основной цвет 🎨")
    return COLOR


async def color_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем цвет"""
    context.user_data["color"] = update.message.text
    await update.message.reply_text("Опишите, что должно быть на вашей аватарке? 🖼")
    return DESCRIPTION


async def description_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем описание"""
    context.user_data["description"] = update.message.text

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("LOW 😐", callback_data="detail_low"),
            InlineKeyboardButton("MEDIUM 🧐", callback_data="detail_medium"),
            InlineKeyboardButton("HIGH 💥", callback_data="detail_high"),
        ]
    ])

    await update.message.reply_text(
        "Выберите уровень детализации вашей аватарки:\n"
        "LOW 😐 / MEDIUM 🧐 / HIGH 💥",
        reply_markup=keyboard
    )
    return DETAIL


async def detail_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем уровень детализации и показываем реквизиты"""
    query = update.callback_query
    await query.answer()

    detail_map = {
        "detail_low": ("LOW 😐", 15),
        "detail_medium": ("MEDIUM 🧐", 30),
        "detail_high": ("HIGH 💥", 40),
    }

    detail_name, price = detail_map[query.data]
    context.user_data["detail"] = detail_name
    context.user_data["price"] = price

    await query.message.reply_text(
        f"РЕКВИЗИТЫ ДЛЯ ОПЛАТЫ:\n"
        f"5536 9177 5672 3414 Т-Банк.\n"
        f"{price} рублей."
    )

    await query.message.reply_text(
        "Пожалуйста, отправьте скриншот оплаты. 📸"
    )
    return PAYMENT_SCREENSHOT


async def payment_screenshot_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получаем скриншот оплаты и отправляем всё админу"""
    user = update.message.from_user
    user_data = context.user_data

    # Сохраняем chat_id пользователя
    user_chats[user.id] = update.message.chat_id

    # Создаём заказ
    order_counter[0] += 1
    order_id = order_counter[0]

    orders[order_id] = {
        "user_id": user.id,
        "username": user.username or "нет username",
        "nickname": user_data.get("nickname", "—"),
        "color": user_data.get("color", "—"),
        "description": user_data.get("description", "—"),
        "detail": user_data.get("detail", "—"),
        "price": user_data.get("price", 0),
    }

    # Сохраняем фото
    if update.message.photo:
        orders[order_id]["photo_file_id"] = update.message.photo[-1].file_id
    elif update.message.document:
        orders[order_id]["photo_file_id"] = update.message.document.file_id
    else:
        orders[order_id]["photo_file_id"] = None

    # Формируем сообщение для админа
    admin_message = (
        f"📦 НОВЫЙ ЗАКАЗ #{order_id}\n"
        f"══════════════════\n"
        f"👤 Пользователь: @{user.username or 'нет username'}\n"
        f"🔠 Никнейм: {user_data.get('nickname', '—')}\n"
        f"🎨 Основной цвет: {user_data.get('color', '—')}\n"
        f"🖼 Описание: {user_data.get('description', '—')}\n"
        f"📊 Детализация: {user_data.get('detail', '—')}\n"
        f"💰 Цена: {user_data.get('price', 0)} руб.\n"
        f"══════════════════\n"
        f"Принять: /accept_{order_id}\n"
        f"Отклонить: /decline_{order_id}\n"
    )

    # Ищем админа и отправляем ему
    # Бот не может отправить сообщение по username напрямую,
    # поэтому админ должен сначала написать /start боту
    admin_chat_id = context.bot_data.get("admin_chat_id")

    if admin_chat_id:
        await context.bot.send_message(chat_id=admin_chat_id, text=admin_message)

        # Отправляем скриншот оплаты админу
        if orders[order_id].get("photo_file_id"):
            try:
                await context.bot.send_photo(
                    chat_id=admin_chat_id,
                    photo=orders[order_id]["photo_file_id"],
                    caption=f"💳 Скриншот оплаты к заказу #{order_id}"
                )
            except Exception:
                await context.bot.send_document(
                    chat_id=admin_chat_id,
                    document=orders[order_id]["photo_file_id"],
                    caption=f"💳 Скриншот оплаты к заказу #{order_id}"
                )
    else:
        await update.message.reply_text(
            "⚠️ Админ ещё не активировал бота. "
            "Заказ сохранён и будет отправлен позже."
        )

    await update.message.reply_text(
        "✅ Ваш заказ отправлен! Ожидайте подтверждения. 🌙"
    )

    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена заказа"""
    await update.message.reply_text(
        "❌ Заказ отменён.",
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END


async def accept_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Принять заказ (только для админа)"""
    user = update.message.from_user
    if user.username != ADMIN_USERNAME:
        await update.message.reply_text("⛔ У вас нет доступа.")
        return

    text = update.message.text  # /accept_1
    try:
        order_id = int(text.split("_", 1)[1])
    except (IndexError, ValueError):
        await update.message.reply_text("❌ Неверный формат. Используйте /accept_ID")
        return

    if order_id not in orders:
        await update.message.reply_text("❌ Заказ не найден.")
        return

    order = orders[order_id]
    user_chat_id = user_chats.get(order["user_id"])

    if user_chat_id:
        await context.bot.send_message(
            chat_id=user_chat_id,
            text=(
                "✅ Ваш заказ был принят.\n"
                "Ожидаемое время выполнения заказа: от 1 до 2 дней. 🌙"
            )
        )
        await update.message.reply_text(f"✅ Заказ #{order_id} принят. Клиент уведомлён.")
    else:
        await update.message.reply_text("⚠️ Не удалось найти чат пользователя.")


async def decline_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отклонить заказ (только для админа)"""
    user = update.message.from_user
    if user.username != ADMIN_USERNAME:
        await update.message.reply_text("⛔ У вас нет доступа.")
        return

    text = update.message.text  # /decline_1
    try:
        order_id = int(text.split("_", 1)[1])
    except (IndexError, ValueError):
        await update.message.reply_text("❌ Неверный формат. Используйте /decline_ID")
        return

    if order_id not in orders:
        await update.message.reply_text("❌ Заказ не найден.")
        return

    order = orders[order_id]
    user_chat_id = user_chats.get(order["user_id"])

    if user_chat_id:
        await context.bot.send_message(
            chat_id=user_chat_id,
            text=(
                "❌ Ваш заказ был отклонён.\n"
                "Возможно, вы отправили неверные данные для аватарки "
                "или скриншот оплаты некорректен."
            )
        )
        await update.message.reply_text(f"❌ Заказ #{order_id} отклонён. Клиент уведомлён.")
    else:
        await update.message.reply_text("⚠️ Не удалось найти чат пользователя.")


async def send_pfp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Отправить аватарку пользователю.
    Формат: /AuroraPFP @username — ответом на фото
    Только для админа.
    """
    user = update.message.from_user
    if user.username != ADMIN_USERNAME:
        await update.message.reply_text("⛔ У вас нет доступа.")
        return

    # Парсим username из команды
    text = update.message.text  # /AuroraPFP @username
    parts = text.split()
    if len(parts) < 2:
        await update.message.reply_text(
            "❌ Формат: /AuroraPFP @username\n"
            "Отправьте команду ответом на фото."
        )
        return

    target_username = parts[1].replace("@", "")

    # Проверяем что это ответ на фото
    reply = update.message.reply_to_message
    if not reply or not reply.photo:
        await update.message.reply_text(
            "❌ Отправьте команду ОТВЕТОМ на фото (reply на сообщение с фото)."
        )
        return

    photo_file_id = reply.photo[-1].file_id

    # Ищем user_id по username в заказах
    target_user_id = None
    for oid, order in orders.items():
        if order.get("username", "").lower() == target_username.lower():
            target_user_id = order["user_id"]
            break

    if target_user_id and target_user_id in user_chats:
        target_chat_id = user_chats[target_user_id]
        await context.bot.send_photo(
            chat_id=target_chat_id,
            photo=photo_file_id,
            caption="🌙 Ваша аватарка от Aurora PFP готова! Спасибо за заказ! 🌩"
        )
        await update.message.reply_text(f"✅ Аватарка отправлена @{target_username}!")
    else:
        await update.message.reply_text(
            f"❌ Пользователь @{target_username} не найден в заказах "
            f"или не начинал диалог с ботом."
        )


async def register_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Регистрируем chat_id админа при /start"""
    user = update.message.from_user
    if user.username == ADMIN_USERNAME:
        context.bot_data["admin_chat_id"] = update.message.chat_id


async def post_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вызывается вместе со start для регистрации админа"""
    await register_admin(update, context)
    await start(update, context)


def main():
    app = ApplicationBuilder().token(TOKEN).build()

    # Диалог заказа
    conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(button_handler, pattern="^(order_pfp|see_prices)$")
        ],
        states={
            NICKNAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, nickname_handler)
            ],
            COLOR: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, color_handler)
            ],
            DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, description_handler)
            ],
            DETAIL: [
                CallbackQueryHandler(
                    detail_handler,
                    pattern="^detail_(low|medium|high)$"
                )
            ],
            PAYMENT_SCREENSHOT: [
                MessageHandler(
                    (filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND,
                    payment_screenshot_handler
                )
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Команда /start
    app.add_handler(CommandHandler("start", post_start))

    # Диалог заказа
    app.add_handler(conv_handler)

    # Команды принятия/отклонения (для админа)
    app.add_handler(MessageHandler(
        filters.Regex(r"^/accept_\d+$"), accept_order
    ))
    app.add_handler(MessageHandler(
        filters.Regex(r"^/decline_\d+$"), decline_order
    ))

    # Команда отправки PFP
    app.add_handler(CommandHandler("AuroraPFP", send_pfp))

    print("🌙 Aurora PFP Bot запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
