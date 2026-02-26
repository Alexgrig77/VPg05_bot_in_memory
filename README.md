# VPg05 Bot and Memory

Проект бота с векторной памятью: работа с Pinecone для хранения и поиска по эмбеддингам (документы, диалоги и т.д.).

## Стек

- Python 3.9+
- **Pinecone** — векторная БД (долговременная память бота)
- **OpenAI** — эмбеддинги и чат (ответы помощника)
- **pyTelegramBotAPI** — Telegram-бот
- **python-dotenv** — переменные окружения

## Запуск

1. Клонировать репозиторий, перейти в каталог проекта.
2. Создать виртуальное окружение и установить зависимости:
   ```bash
   pip install -r requirements.txt
   ```
3. Скопировать `.env.example` в `.env`, заполнить:
   - `PINECONE_API_KEY` — ключ Pinecone
   - `PINECONE_INDEX_NAME` (или хост индекса)
   - `OPENAI_API_KEY` — для эмбеддингов по тексту (если не передаётся своя `embedding_fn`)
4. Создать индекс в Pinecone с нужной размерностью (например, 1536 для `text-embedding-3-small`).
5. Запуск Telegram-бота: `python telegram_bot.py` (нужны `TELEGRAM_BOT_TOKEN`, `OPENAI_API_KEY`, переменные Pinecone в `.env`).

### Команды бота

| Действие | Описание |
|----------|----------|
| `/start` | Приветствие и краткое описание возможностей |
| Любой текст | Сообщение сохраняется в память (Pinecone, namespace = chat_id), по нему подбирается контекст из памяти, ответ формируется через OpenAI Chat и тоже сохраняется в память |

## Модуль `pinecone_manager` — API

Класс **`PineconeManager`** — единая точка работы с индексом Pinecone (запись/чтение/удаление).

### Инициализация

- `api_key` — ключ (или `PINECONE_API_KEY`)
- `index_name` или `index_host` — индекс
- `namespace` — пространство имён по умолчанию
- `embed_model` — модель OpenAI для эмбеддингов
- `embedding_fn` — своя функция `(list[str]) -> list[list[float]]` вместо OpenAI

### Запись

| Метод | Описание |
|-------|----------|
| `upsert_vectors(vectors, namespace?)` | Список dict: `id`, `values`, опц. `metadata` |
| `upsert_vectors_simple(ids, values, metadatas?, namespace?)` | Отдельные списки id, векторов и метаданных |
| `upsert_documents(ids, texts, metadatas?, namespace?)` | Тексты → эмбеддинги → запись |
| `upsert_document(id_, text, metadata?, namespace?)` | Один документ |
| `upsert_from_records(records, id_field, text_field, values_field?, namespace?)` | Список dict: либо готовые векторы (`values_field`), либо текст для эмбеддинга (`text_field`) |

### Чтение

| Метод | Описание |
|-------|----------|
| `query_by_vector(vector, top_k?, namespace?, filter_?, ...)` | Поиск по вектору |
| `query_by_text(text, top_k?, namespace?, filter_?, ...)` | Поиск по тексту (текст → эмбеддинг → query) |
| `query_by_texts(texts, top_k?, ...)` | Несколько запросов по текстам |
| `fetch(ids, namespace?)` | Векторы по id |
| `fetch_one(id_, namespace?)` | Один вектор по id |

### Удаление

| Метод | Описание |
|-------|----------|
| `delete(ids?, filter_?, namespace?, delete_all?)` | По id, по filter или всё в namespace |

## Планы

- Опциональная поддержка других провайдеров эмбеддингов и чата.
