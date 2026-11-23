<div align="center">

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset=".github/assets/banner-compact-still.svg">
  <source media="(max-width: 700px)" srcset=".github/assets/banner-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset=".github/assets/banner-still.svg">
  <img src=".github/assets/banner.svg" width="100%" alt="do4-agent — инструкции и Python-инструменты для курсов Moodle do4.pskgu.ru: чтение, снимок вопросов, план и проверка формата без отправки">
</picture>

<br/>

<sub><b>ПЕРЕНОСИМЫЙ НАБОР ДЛЯ ИИ-АГЕНТА</b> · MOODLE <code>do4.pskgu.ru</code> · PYTHON 3.10+ · ТОЛЬКО ЧТЕНИЕ И ЛОКАЛЬНЫЕ ФАЙЛЫ</sub>

<br/><br/>

<a href="README.md#установка"><img src=".github/assets/badge-python.svg" width="118" alt="Python 3.10+"></a>&nbsp;
<a href="tests/test_do4_agent.py"><img src=".github/assets/badge-tests.svg" width="96" alt="15 тестов без сети"></a>&nbsp;
<a href="docs/security.md"><img src=".github/assets/badge-readonly.svg" width="168" alt="Отправка ответов — вне набора"></a>&nbsp;
<a href="LICENSE"><img src=".github/assets/badge-license.svg" width="110" alt="Лицензия MIT"></a>

<br/><br/>

<a href="AGENTS.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-agent-dark.svg"><img src=".github/assets/seal-agent.svg" width="148" alt="Правила для агента — AGENTS.md"></picture></a>&nbsp;&nbsp;<a href="SKILL.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-quiz-dark.svg"><img src=".github/assets/seal-quiz.svg" width="148" alt="Навык и порядок работы с тестами — SKILL.md"></picture></a>&nbsp;&nbsp;<a href="docs/security.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-security-dark.svg"><img src=".github/assets/seal-security.svg" width="148" alt="Безопасность, cookie и границы — docs/security.md"></picture></a>&nbsp;&nbsp;<a href="docs/quiz-guide.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-docs-dark.svg"><img src=".github/assets/seal-docs.svg" width="148" alt="Практика работы с тестами — docs/quiz-guide.md"></picture></a>

</div>

---

## Зачем этот репозиторий

Комплект помогает разобраться с курсами Moodle **do4.pskgu.ru**: прочитать задание целиком, собрать вопросы уже открытой попытки, подготовить план ответов с обоснованиями и проверить его формат — прежде чем что-то решать руками.

Это **не приложение и не привязка к агентской платформе**. Это текстовые инструкции (`AGENTS.md`, `SKILL.md`) плюс небольшие Python-инструменты, которые вы кладёте в свой репозиторий или подключаете к своему ИИ-агенту.

```diff
- Угадывать ответы по памяти и надеяться на «вроде подходит»
+ Прочитать страницу целиком → снять вопросы открытой попытки → собрать план с обоснованием → проверить формат и паузу → отправить самому
```

<div align="center">
<picture>
  <source media="(max-width: 760px)" srcset=".github/assets/pipeline-compact.svg">
  <img src=".github/assets/pipeline.svg" width="100%" alt="Маршрут: view, snapshot, plan, check-plan — внутри набора; отправка ответов — вне набора">
</picture>
</div>

## Что внутри

```text
README.md          — установка, доступ к Moodle, примеры команд
AGENTS.md          — правила для ИИ-агента (и AGENT.md — то же имя для других сред)
SKILL.md           — краткий навык: границы, порядок, инструменты
do4_agent/         — чтение страниц, вопросы, план ответов, загрузка вложений
docs/              — практика работы с тестами и безопасность
examples/          — вымышленные примеры формата снимка и плана
tests/             — автономные проверки на искусственных данных
tools/             — генератор графики витрины (без сети)
.github/assets/    — баннеры, печати, схема и колофон (собраны из кода)
.github/workflows/ — CI: тесты на 3.10–3.13, black/ruff, сверка графики
pyproject.toml     — пакет do4-agent, команда do4-agent, настройки линтеров
SECURITY.md        — как сообщить об уязвимости и что делать с утёкшим cookie
CONTRIBUTING.md    — окружение, проверки и правила для изменений
LICENSE            — MIT
```

**Требуется отдельный ИИ-агент и его среда.** Инструменты намеренно не начинают попытки, не выбирают ответы на сайте и не отправляют формы. Если пользователь разрешает такие действия, агенту нужны браузер или другие совместимые средства в его среде; этот комплект их не предоставляет и не гарантирует.

## Установка

Перенесите содержимое архива в корень нового репозитория и подключите его к своему ИИ-агенту. Попросите агента прочитать `AGENTS.md` и `SKILL.md`.

Нужны Python **3.10+** и доступ к установке зависимостей.

**Windows / PowerShell:**

```powershell
py -3 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe -m do4_agent --help
```

**Linux / macOS:**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m do4_agent --help
```

Дальше команды запускаются из корня репозитория. На Windows вместо `python` используйте `.\\.venv\\Scripts\\python.exe`, на Linux/macOS — `.venv/bin/python`.

<details>
<summary><b>Установка пакетом и проверка без сети</b></summary>
<br/>

```bash
pip install -e .                      # пакет do4-agent с командой do4-agent
do4-agent --help
python -m unittest discover -s tests -v
```

Тесты используют искусственные данные и не обращаются к Moodle. Стиль проверяют `black --check` и `ruff check` (настройки — в `pyproject.toml`); то же самое делает `make test` / `make style`.
</details>

## Доступ к Moodle

1. Самостоятельно войдите в до4 на компьютере, где будет выполняться инструмент. Он не вводит пароль и не обходит ограничения доступа.
2. Создайте локальный файл **вне репозитория**: по умолчанию `~/.do4-agent/cookie.txt` (Windows: `%USERPROFILE%\\.do4-agent\\cookie.txt`). В одну строку — заголовок Cookie с `MoodleSession`; `MOODLEID1_` необязателен. Сессия истекла — обновите файл сами.
3. Не присылайте cookie, пароли и токены в чат, не добавляйте их в скрипты, журналы, Git и архивы. Ограничьте доступ к файлу средствами ОС. При раскрытии завершите сессию и войдите снова.
4. Путь можно задать через `DO4_COOKIE_FILE` или опцию `--cookie-file` **перед** командой. На странице входа инструмент останавливается.

Инструмент посылает cookie только на `https://do4.pskgu.ru` и не следует перенаправлениям на другие сайты. Если у среды агента нет доступа к до4 или к локальному файлу, ей нужен предусмотренный этой средой способ запускать команды там, где доступ есть; в комплект он не входит.

## Команды

### Изучить курс, раздел или задание

```bash
python -m do4_agent view course 302
python -m do4_agent view section 2014
python -m do4_agent view quiz 4417
python -m do4_agent view assign 29769
python -m do4_agent view feedback 4424
```

Идентификаторы замените на нужные. Команда показывает текст страницы и ссылки, в том числе описание задания. Вывод может содержать личные данные и материалы курса — не публикуйте его без проверки.

Скачать конкретное вложение Moodle, найденное на странице:

```bash
python -m do4_agent download 'https://do4.pskgu.ru/pluginfile.php/...' --output private/template.docx
```

Принимаются только ссылки `pluginfile.php`; файлы не перезаписываются, размер ограничен 25 МиБ (`--max-mb N` меняет лимит). Внешние сайты и формы открывайте отдельно.

### План для уже открытой попытки

После отдельного разрешения на начало попытки и проверки лимитов откройте её в Moodle, затем возьмите `cmid` и `attempt` из адреса:

```bash
python -m do4_agent snapshot --cmid 4417 --attempt 123456 --output private/questions.json
python -m do4_agent plan private/questions.json --output private/plan.json
# Заполните selected точными текстами вариантов; в note запишите обоснование.
python -m do4_agent check-plan private/questions.json private/plan.json
```

`snapshot` читает вопросы существующей попытки — не начинает её и не отправляет ответы. `check-plan` проверяет формат, пропуски и совпадение вариантов, но **не проверяет фактическую правильность**. Сопоставления, выпадающие списки, ввод текста и медиа требуют ручной проверки; снимок сверяйте со страницами Moodle. Примеры — в [`examples/`](examples/README.md).

Установленное пользователем правило: **случайный минимум 240–300 секунд после последнего изменения JSON со собранными вопросами и до отправки**. Снимок хранит выбранный минимум, `check-plan` показывает остаток по времени изменения файла. Ожидание локальное, часы Moodle не меняются. Инструмент ничего не отправляет; если отправка через другие средства явно разрешена, агент сам соблюдает правило и независимо проверяет результат.

Эссе, текстовые ответы, обратную связь и файлы агент готовит пользователю; отправка — только по отдельному явному разрешению. Личные анкеты нельзя достоверно заполнить без сведений от самого человека.

<details>
<summary><b>Что именно проверяет check-plan</b></summary>
<br/>

| Проверка | Что означает |
|---|---|
| каждый `slot` ровно один раз | в плане нет пропусков и дублей вопросов |
| выбран точный текст варианта | вариант встречается в снимке ровно один раз |
| radio — ровно один ответ | checkbox может требовать несколько |
| заполнен `note` | у каждого ответа есть обоснование |
| остаток паузы | считается от `mtime` файла снимка |

Ни один из пунктов не подтверждает правильность ответа. Формулировки и типы вопросов берите из интерфейса Moodle.
</details>

## Проверка

```bash
python -m unittest discover -s tests -v
```

Файлы в `private/` игнорируются Git, но не шифруются. Перед публикацией проверяйте архив и коммиты на секреты и личные материалы — подробности в [`docs/security.md`](docs/security.md) и [`SECURITY.md`](SECURITY.md). Правила для агента — [`AGENTS.md`](AGENTS.md), практика работы с тестами — [`docs/quiz-guide.md`](docs/quiz-guide.md), правила для изменений — [`CONTRIBUTING.md`](CONTRIBUTING.md).

<details>
<summary><b>Графика витрины пересобирается из кода</b></summary>
<br/>

Баннеры, печати, схема и колофон — это SVG, построенные скриптом без сторонних ассетов и без сети:

```bash
python3 tools/build-assets.py           # .github/assets/*.svg
node tools/render-png.mjs               # опционально: PNG-превью и social-preview.png
```

Цвета заданы CSS-переменными, поэтому картинки сами переключаются в тёмную тему GitHub; у анимаций есть неподвижная версия для `prefers-reduced-motion`. Вручную правьте `tools/build-assets.py`, а не готовые файлы.
</details>

---

<div align="center">
  <img src=".github/assets/signature.svg" width="100%" alt="Читать курс, а не угадывать ответы. do4-agent — инструкции и инструменты, без отправки.">
</div>
