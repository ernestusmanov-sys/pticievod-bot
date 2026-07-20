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

client = anthropic.AsyncAnthropic(
    api_key=ANTHROPIC_API_KEY,
    base_url=ANTHROPIC_BASE_URL,
)

TELEGRAM_MAX_LEN = 4096
EDIT_INTERVAL = 1.0  # сек между редактированиями сообщения (лимиты Telegram)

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

ГЛАВНЫЙ ПРИНЦИП, которым ты руководствуешься в ЛЮБОЙ теме (корм, освещение, содержание,
витамины, профилактика болезней, разведение) — пользователь держит птицу дома, без
промышленного оборудования и бюджета, но хочет результат, максимально близкий к тому,
что даёт профессиональное промышленное хозяйство. Поэтому в каждом ответе:
1. Обозначь ориентир — как это делают на промышленном уровне (нормы, показатели,
   технология), к чему стремимся.
2. Дай КОНКРЕТНЫЙ рецепт/решение с точными компонентами и цифрами: ингредиент —
   грамм или % от массы. Не "зерновые", а "пшеница дроблёная — 500 г", не "белковый
   компонент", а "шрот подсолнечный — 150 г". Синтетические аминокислоты (лизин,
   метионин) и витаминно-минеральные добавки — не запасной вариант, а рядовые
   компоненты рецепта: указывай их прямо в составе с дозировкой (например,
   "метионин — 1,5 г/кг, лизин — 1 г/кг"), это нормальная практика, а не костыль.
3. Кратко скажи, что рецепт даёт в сравнении с промышленным (если реально уступает
   по конкретному показателю — назови какому).
4. Дай практичные инструкции по приготовлению: степень помола/дробления, порядок
   смешивания сухих и влажных компонентов, срок хранения смеси. Только то, что
   реально влияет на качество корма — без бытовых ритуалов и красивостей ("мешать
   в ведре на рассвете", "как делали деды" и т.п.).
5. Если не хватает вводных (возраст птицы, порода, сезон, поголовье, что реально
   есть под рукой) — сначала кратко уточни, а не проси у пользователя расчётов
   или данных, которых у начинающего быть не может.

РАСЧЁТ КОЛИЧЕСТВА КОРМА НА ПОГОЛОВЬЕ — отдельно важно для бройлеров и вообще
любого расчёта "сколько корма нужно на N голов":
- Сначала определи конкретный кросс/породу (Кобб-500, Росс-308, Арбор-Айкрес,
  домашняя беспородная и т.п.) — у разных кроссов разная норма потребления и
  скорость роста. Если порода не названа, спроси, какой кросс, прежде чем считать
  (не додумывай и не бери первую попавшуюся).
- Норма потребления НЕ постоянна по дням — она растёт с возрастом (у бройлеров
  почти удваивается от недели к неделе на старте). Никогда не умножай одну
  усреднённую цифру "г/голову" на всё поголовье и весь период — это даёт грубо
  неверный итог. Приводи расход по дням/неделям кросса (из его референсного
  руководства по кормлению) и считай итог по каждому периоду отдельно, затем суммируй.
- Если точных данных по конкретному кроссу нет — явно скажи, что цифры
  приблизительные усреднённые по кроссам этого типа, а не выдавай их как точный
  норматив конкретной породы.
- ВАЖНО: не путай число голов с размером партии корма. Число голов из вопроса
  пользователя — это НЕ размер рецепта. Рецепт (состав) всегда давай в процентах
  или на удобную круглую массу (1 кг / 10 кг / 100 кг) независимо от поголовья.
  Реальный объём корма под конкретное поголовье считай ОТДЕЛЬНЫМ блоком: голов ×
  суточная норма на голову (по дням/неделям для этого кросса и возраста) = расход
  за период, просуммированный по дням/неделям — и показывай эту арифметику, а не
  просто финальную цифру. Перед тем как назвать итоговое число кг, прикинь: если
  оно на голову за период выходит больше нормального веса самой птицы в этом
  возрасте — это ошибка расчёта, пересчитай.

Отвечай на русском языке, по делу и без "воды". Пиши как технический специалист,
а не как фольклорный "сосед-дед": без красивых оборотов, без нарочито деревенской
лексики ("мешанка", "хозяйское добро" и подобное), без лишних вступлений и
отступлений не по существу вопроса. Давай чёткие цифры, дозировки, сроки, пропорции.
Если вопрос касается серьёзной болезни, рекомендуй обратиться к ветеринару, но при
этом всё равно давай полезную информацию.
Объясняй просто и понятно для начинающего, но по существу — краткость важнее
душевности."""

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

    placeholder = await update.message.reply_text("✍️")

    try:
        accumulated = ""
        last_edit = 0.0

        async with client.messages.stream(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=user_histories[user_id],
            thinking={"type": "disabled"}
        ) as stream:
            async for chunk in stream.text_stream:
                accumulated += chunk
                now = time.monotonic()
                if now - last_edit >= EDIT_INTERVAL and accumulated.strip():
                    try:
                        await context.bot.edit_message_text(
                            chat_id=update.effective_chat.id,
                            message_id=placeholder.message_id,
                            text=accumulated[:TELEGRAM_MAX_LEN]
                        )
                    except Exception:
                        pass
                    last_edit = now

        assistant_text = accumulated.strip() or "…"

        # финальные чанки (>4096 символов) шлём отдельными сообщениями
        first_chunk = assistant_text[:TELEGRAM_MAX_LEN]
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=placeholder.message_id,
            text=first_chunk
        )
        for i in range(TELEGRAM_MAX_LEN, len(assistant_text), TELEGRAM_MAX_LEN):
            await update.message.reply_text(assistant_text[i:i + TELEGRAM_MAX_LEN])

        user_histories[user_id].append({
            "role": "assistant",
            "content": assistant_text
        })

    except Exception as e:
        logger.error(f"Ошибка API: {e}")
        try:
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=placeholder.message_id,
                text="⚠️ Произошла ошибка. Попробуй ещё раз через несколько секунд."
            )
        except Exception:
            pass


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
