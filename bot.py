import os
import random
import asyncio
import uuid
import httpx

from telegram import Update
from telegram.ext import (
    Application,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
XROCKET_API_KEY = os.environ["XROCKET_API_KEY"]

# Сума призу
PRIZE_AMOUNT = "0.03"

# Валюта
ASSET = "USDT"

# Через скільки секунд обирати переможця
# 1800 секунд = 30 хвилин
DRAW_DELAY = 1800

XROCKET_URL = "https://pay.api.xrocket.exchange/api/v1/transfer"

# Тут зберігатимуться учасники для кожного поста
giveaways = {}


async def send_xrocket_payment(user_id: int):
    headers = {
        "Authorization": f"Bearer {XROCKET_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "target": str(user_id),
        "targetType": "telegram_user_id",
        "asset": ASSET,
        "amount": PRIZE_AMOUNT,
        "description": "🎁 BestKoins random comment reward",
        "clientTransferId": str(uuid.uuid4()),
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            XROCKET_URL,
            headers=headers,
            json=payload,
        )

        response.raise_for_status()
        return response.json()


async def finish_giveaway(
    application: Application,
    chat_id: int,
    thread_id: int,
):
    await asyncio.sleep(DRAW_DELAY)

    key = (chat_id, thread_id)
    giveaway = giveaways.get(key)

    if not giveaway:
        return

    participants = list(giveaway["participants"].values())

    if not participants:
        giveaways.pop(key, None)
        return

    winner = random.choice(participants)

    try:
        await send_xrocket_payment(winner["id"])

        if winner["username"]:
            winner_name = f"@{winner['username']}"
        else:
            winner_name = winner["name"]

        text = (
            "🎉 Є переможець!\n\n"
            f"💬 Випадковий коментар: {winner_name}\n"
            f"💰 Нагорода: ${PRIZE_AMOUNT} USDT\n\n"
            "🚀 Виплачено через xRocket"
        )

    except Exception as e:
        print("xRocket payment error:", e)

        text = (
            "⚠️ Переможця обрано, але виплата не пройшла.\n"
            "Адміністратор перевірить xRocket."
        )

    try:
        await application.bot.send_message(
            chat_id=chat_id,
            text=text,
            message_thread_id=thread_id,
        )
    except Exception as e:
        print("Telegram send error:", e)

    giveaways.pop(key, None)


async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message

    if not message:
        return

    # Ігноруємо ботів
    user = message.from_user

    if not user or user.is_bot:
        return

    # Коментар до поста в discussion group
    thread_id = message.message_thread_id

    if not thread_id:
        return

    chat_id = message.chat_id
    key = (chat_id, thread_id)

    # Створюємо розіграш при першому коментарі
    if key not in giveaways:
        giveaways[key] = {
            "participants": {},
        }

        asyncio.create_task(
            finish_giveaway(
                context.application,
                chat_id,
                thread_id,
            )
        )

    # Одна людина = один шанс,
    # навіть якщо вона написала 20 коментарів
    giveaways[key]["participants"][user.id] = {
        "id": user.id,
        "username": user.username,
        "name": user.full_name,
    }


async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    print("Telegram error:", context.error)


def main():
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(
        MessageHandler(
            filters.ALL,
            handle_message,
        )
    )

    application.add_error_handler(error_handler)

    print("BestKoins Giveaway Bot started")

    application.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
