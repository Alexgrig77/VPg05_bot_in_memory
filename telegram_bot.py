"""
Телеграм-бот помощник с долговременной памятью в Pinecone.
Вся информация о диалоге с пользователем хранится через PineconeManager.
"""

import logging
import os
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv
import telebot
from openai import OpenAI

from pinecone_manager import PineconeManager

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("Задайте TELEGRAM_BOT_TOKEN в .env")

bot = telebot.TeleBot(BOT_TOKEN)
memory = PineconeManager()

# Клиент OpenAI для чата (тот же base_url, что и в менеджере)
_openai_kw: dict[str, Any] = {"api_key": os.getenv("OPENAI_API_KEY")}
if os.getenv("OPENAI_BASE_URL"):
    _openai_kw["base_url"] = os.getenv("OPENAI_BASE_URL")
openai_client = OpenAI(**_openai_kw)

CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
MEMORY_TOP_K = 8


def _namespace(chat_id: int) -> str:
    return str(chat_id)


def _get_memory_context(chat_id: int, query_text: str) -> str:
    """Достаёт из памяти релевантные фрагменты по запросу пользователя."""
    try:
        resp = memory.query_by_text(
            query_text,
            top_k=MEMORY_TOP_K,
            namespace=_namespace(chat_id),
            include_metadata=True,
        )
        if not resp.matches:
            return ""
        lines = []
        for m in resp.matches:
            role = (m.metadata or {}).get("role", "user")
            text = (m.metadata or {}).get("text", "")
            if text:
                lines.append(f"{role}: {text}")
        return "\n".join(lines) if lines else ""
    except Exception:
        return ""


def _reply_with_llm(chat_id: int, user_text: str) -> str:
    """Формирует ответ через OpenAI Chat, опираясь на память."""
    context = _get_memory_context(chat_id, user_text)
    system = (
        "Ты дружелюбный помощник в Telegram. Отвечай кратко и по делу. "
        "Учитывай контекст из памяти о предыдущих сообщениях пользователя."
    )
    if context:
        system += f"\n\nКонтекст из памяти диалога:\n{context}"

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_text},
    ]
    try:
        resp = openai_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            max_tokens=1024,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Ошибка при обращении к модели: {e}"


@bot.message_handler(commands=["start"])
def cmd_start(message: telebot.types.Message) -> None:
    bot.reply_to(
        message,
        "Привет! Я бот с памятью: всё, что мы обсуждаем, сохраняется. "
        "Просто пиши — я буду помнить контекст и отвечать с учётом прошлых сообщений.",
    )


@bot.message_handler(func=lambda m: True, content_types=["text"])
def on_text(message: telebot.types.Message) -> None:
    user_text = (message.text or "").strip()
    if not user_text:
        return

    chat_id = message.chat.id
    ns = _namespace(chat_id)

    # Сохраняем сообщение пользователя в память (с дедупликацией)
    user_result = memory.store_fragment_if_new(
        user_text,
        metadata={"role": "user", "user_id": message.from_user.id, "text": user_text},
        namespace=ns,
        update_if_similar=True,
    )
    score = user_result.get("score")
    logger.info(
        "memory user: action=%s%s",
        user_result.get("action", "?"),
        f", similarity={score:.3f}" if score is not None else "",
    )

    # Ответ с учётом памяти
    reply = _reply_with_llm(chat_id, user_text)

    # Отправляем ответ
    bot.reply_to(message, reply)

    # Сохраняем ответ бота в память
    reply_result = memory.store_fragment_if_new(
        reply,
        metadata={"role": "assistant", "text": reply},
        namespace=ns,
        update_if_similar=True,
    )
    score = reply_result.get("score")
    logger.info(
        "memory assistant: action=%s%s",
        reply_result.get("action", "?"),
        f", similarity={score:.3f}" if score is not None else "",
    )


def main() -> None:
    # Увеличенные таймауты для медленной сети / нестабильного доступа к api.telegram.org
    bot.infinity_polling(
        timeout=60,
        long_polling_timeout=60,
    )


if __name__ == "__main__":
    main()
