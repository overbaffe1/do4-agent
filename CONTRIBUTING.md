# Как участвовать

Спасибо, что хотите помочь. Набор маленький, поэтому правила простые.

## Окружение

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install black ruff
```

## Перед pull request

```bash
.venv/bin/python -m unittest discover -s tests -v   # тесты без сети
black --check -l 100 do4_agent tests tools          # формат
ruff check do4_agent tests tools                    # линт
python3 tools/build-assets.py                       # если трогали графику
```

CI (`.github/workflows/python.yml`) прогоняет то же самое на Python 3.10–3.13 и дополнительно
проверяет, что `.github/assets` совпадает с результатом `tools/build-assets.py`.

## Что приветствуется

- Уточнения формулировок в `AGENTS.md`, `SKILL.md`, `docs/`.
- Разбор новых типов вопросов Moodle в `do4_agent/parse.py` — с тестом на искусственном HTML.
- Улучшение сообщений об ошибках и подсказок `check-plan`.

## Чего просим не делать

- Не добавлять код, который начинает попытку, выбирает ответы на сайте или отправляет формы:
  это осознанная граница набора.
- Не коммитить cookie, `private/`, скачанные материалы курса, персональные данные и реальные
  вопросы тестов — даже в тестах и примерах. Используйте вымышленные данные.
- Не публиковать чужие ответы и материалы без разрешения.

## Стиль

Python 3.10+, `black` с длиной строки 100, `ruff` с правилами из `pyproject.toml`.
Тексты — по-русски, интерфейс инструментов тоже; комментарии в коде допустимы на английском.
