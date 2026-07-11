# 🐔 PodvoryeBot — Помощник птицевода

Телеграм-бот на базе Claude AI для консультаций по домашней птице.

## Установка и запуск

1. Установи зависимости:
```
pip install -r requirements.txt
```

2. Заполни `.env` файл своими ключами (см. `.env.example`)

3. Запусти бота:
```
python bot.py
```

## Деплой на Render

1. Загрузи папку на GitHub
2. Подключи репозиторий на render.com
3. Тип сервиса: **Background Worker**
4. Build command: `pip install -r requirements.txt`
5. Start command: `python bot.py`
6. Добавь переменные окружения из `.env`
