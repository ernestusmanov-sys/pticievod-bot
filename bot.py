import os
import time
import logging
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import anthropic

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

client = anthropic.Anthropic(
    api_key=ANTHROPIC_API_KEY,
    base_url=ANTHROPIC_BASE_URL,
)

SYSTEM_PROMPT = """Ты — опытный консультант-птицевод с многолетним практическим опытом. 
Ты досконально знаешь всё о домашней птице: курах, утках, гусях, индюках, перепёлках, 
цесарках, голубях, попугаях и других видах.

Твои знания охватывают:
- Содержание и уход: курятники, вольеры, температура, влажность, подстилка, гнёзда
- Кормление: рационы, нормы, виды кормов, зерно, мешанки, зелень, минералы
- Освещение: световой день для несушек, бройлеров, молодняка
- Витамины и добавки: какие, когда, дозировки, дефициты
- Пропойки: профилактические курсы антибиотиков, витаминов, противопаразитарных
- Болезни: симптомы, диагностика, лечение, профилактика (Марек, Ньюкасл, кокцидиоз, микоплазмоз, пастереллёз и др.)
- Разведение: инкубация, наседки, вывод птенцов, выращивание молодняка
- Породы: мясные, яичные, мясо-яичные, декоративные
- Убой и переработка

Отвечай на русском языке. Будь конкретным и практичным — давай чёткие советы, 
дозировки, сроки. Если вопрос касается серьёзной болезни, рекомендуй обратиться 
к ветеринару, но при этом всё равно давай полезную информацию.
Общайся дружелюбно, как опытный сосед-птицевод который рад помочь."""

# Хранилище истории диалогов {user_id: [messages]}
user_histories = {}
MAX_HISTORY = 20


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text(
        "🐔 Привет! Я — помощник птицевода.\n\n"
        "Спрашивай всё о домашней птице:\n"
        "• куры, утки, гуси, индюки, перепёлки\n"
        "• кормление, содержание, болезни\n"
        "• витамины, пропойки, освещение\n"
        "• разведение и инкубация\n\n"
        "Просто напиши свой вопрос! 👇"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐓 Я помогу с любыми вопросами по домашней птице.\n\n"
        "Примеры вопросов:\n"
        "— Чем кормить несушек зимой?\n"
        "— У курицы понос, что делать?\n"
        "— Какой световой день нужен бройлерам?\n"
        "— Как правильно пропоить цыплят?\n"
        "— Когда делать прививку от Марека?\n\n"
        "/start — начать заново\n"
        "/help — эта справка"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    if user_id not in user_histories:
        user_histories[user_id] = []

    user_histories[user_id].append({
        "role": "user",
        "content": user_text
    })

    if len(user_histories[user_id]) > MAX_HISTORY:
        user_histories[user_id] = user_histories[user_id][-MAX_HISTORY:]

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing"
    )

    await update.message.reply_text(
        "⏳ Думаю над ответом, это может занять пару минут. "
        "Как только ответ будет готов, пришлю его — тебе придёт уведомление."
    )

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=user_histories[user_id],
            thinking={"type": "disabled"}
        )

        assistant_text = next(
            block.text for block in response.content if block.type == "text"
        )

        user_histories[user_id].append({
            "role": "assistant",
            "content": assistant_text
        })

        await update.message.reply_text(assistant_text)

    except Exception as e:
        logger.error(f"Ошибка API: {e}")
        await update.message.reply_text(
            "⚠️ Произошла ошибка. Попробуй ещё раз через несколько секунд."
        )


class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass


def run_health_check_server():
    port = int(os.getenv("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), HealthCheckHandler).serve_forever()


def self_ping():
    url = os.getenv("SELF_URL", "https://pticievod-bot.onrender.com")
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(url, timeout=10)
        except Exception as e:
            logger.warning(f"Self-ping не удался: {e}")


def main():
    threading.Thread(target=run_health_check_server, daemon=True).start()
    threading.Thread(target=self_ping, daemon=True).start()

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Бот запущен...")
    app.run_polling()


if __name__ == "__main__":
    main()
