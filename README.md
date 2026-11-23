<div align="center">

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset=".github/assets/banner-compact-still.svg">
  <source media="(max-width: 700px)" srcset=".github/assets/banner-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset=".github/assets/banner-still.svg">
  <img src=".github/assets/banner.svg" width="100%" alt="do4-agent — инструкции и Python-инструменты для курсов Moodle do4.pskgu.ru: чтение, снимок, план, старт попытки, заполнение и отправка по флагу подтверждения">
</picture>

<br/>

<sub><b>ПЕРЕНОСИМЫЙ НАБОР ДЛЯ ИИ-АГЕНТА</b> · MOODLE <code>do4.pskgu.ru</code> · PYTHON 3.10+ · ПОЛНЫЙ ЦИКЛ ПО ЯВНОМУ РАЗРЕШЕНИЮ</sub>

<br/><br/>

<a href="#установка"><img src=".github/assets/badge-python.svg" width="118" alt="Python 3.10+"></a>&nbsp;
<a href="tests/"><img src=".github/assets/badge-tests.svg" width="100" alt="30 тестов на макете Moodle"></a>&nbsp;
<a href="#предохранители"><img src=".github/assets/badge-flags.svg" width="128" alt="Изменяющие действия — только с флагом подтверждения"></a>&nbsp;
<a href="#пауза-240-300-секунд"><img src=".github/assets/badge-pause.svg" width="140" alt="Пауза 240–300 секунд перед POST"></a>&nbsp;
<a href="LICENSE"><img src=".github/assets/badge-license.svg" width="110" alt="Лицензия MIT"></a>

<br/><br/>

<a href="AGENTS.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-agent-dark.svg"><img src=".github/assets/seal-agent.svg" width="148" alt="Правила для агента — AGENTS.md"></picture></a>&nbsp;&nbsp;<a href="SKILL.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-quiz-dark.svg"><img src=".github/assets/seal-quiz.svg" width="148" alt="Навык: порядок работы с тестами — SKILL.md"></picture></a>&nbsp;&nbsp;<a href="docs/security.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-security-dark.svg"><img src=".github/assets/seal-security.svg" width="148" alt="Безопасность, cookie и границы — docs/security.md"></picture></a>&nbsp;&nbsp;<a href="docs/quiz-guide.md"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/seal-docs-dark.svg"><img src=".github/assets/seal-docs.svg" width="148" alt="Практика работы с тестами — docs/quiz-guide.md"></picture></a>

</div>

---

## Зачем этот репозиторий

Агент изучает материалы курса, разбирает задание и при явном разрешении **проходит тест целиком**: начинает попытку, сохраняет ответы и отправляет её один раз — либо только читает и готовит план, если разрешения нет.

```diff
- Копировать вопросы в чат, терять формулировки и надеяться, что отметил правильно
+ Снимок вопросов → план с обоснованиями → проверка формата и паузы → start / fill / finish с флагами → review
```

<div align="center">
<picture>
  <source media="(max-width: 760px)" srcset=".github/assets/pipeline-compact.svg">
  <img src=".github/assets/pipeline.svg" width="100%" alt="Маршрут: view и snapshot читают, plan и check-plan работают локально; start, fill и finish меняют Moodle только по флагу подтверждения">
</picture>
</div>

## Что внутри

```text
README.md          — установка, доступ к Moodle, команды, предохранители
AGENTS.md          — правила для ИИ-агента (и AGENT.md — то же имя для других сред)
SKILL.md           — краткий навык: границы, порядок, инструменты
do4_agent/
  client.py        — HTTP: один GET с проверкой редиректов, один POST без повторов
  parse.py         — разбор страниц и вопросов: radio, checkbox, select, текст, медиа
  quiz.py          — start / fill / finish / review и проверки перед POST
  __main__.py      — CLI
docs/              — практика работы с тестами и безопасность
examples/          — вымышленные примеры снимка и плана
tests/             — 30 проверок на искусственном макете Moodle, без сети
tools/             — генератор графики витрины
.github/workflows/ — CI: тесты на 3.10–3.13, black/ruff, сверка графики
```

**В комплекте нет самого ИИ и готовых ответов.** Нужны отдельный агент и среда, где он может запускать Python и обращаться к до4. Поддержаны типовые `radio`, `checkbox`, выпадающие списки и сопоставления, короткие текстовые поля; эссе, загрузка файлов, перетаскивание и матрицы требуют ручной работы.

## Установка

```powershell
# Windows / PowerShell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m do4_agent --help
```

```bash
# Linux / macOS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m do4_agent --help
```

<details>
<summary><b>Установка пакетом и проверка без сети</b></summary>
<br/>

```bash
pip install -e .                      # пакет do4-agent с командой do4-agent
do4-agent --help
python -m unittest discover -s tests -v
```

Тесты используют искусственный макет Moodle и не обращаются к сайту. Стиль проверяют `black --check` и `ruff check` (настройки — в `pyproject.toml`).
</details>

## Доступ к Moodle

1. Самостоятельно войдите в до4 на компьютере, где выполняется инструмент. Пароль он не вводит и ограничения доступа не обходит.
2. Создайте локальный файл **вне репозитория**: по умолчанию `~/.do4-agent/cookie.txt` (Windows: `%USERPROFILE%\.do4-agent\cookie.txt`). В одну строку — заголовок Cookie с `MoodleSession`; `MOODLEID1_` необязателен. Сессия истекла — обновите файл сами.
3. Не присылайте cookie, пароли и токены в чат, не добавляйте их в скрипты, журналы, Git и архивы. Ограничьте доступ к файлу средствами ОС.
4. Путь можно задать через `DO4_COOKIE_FILE` или опцию `--cookie-file` **перед** командой.

Cookie уходят только на `https://do4.pskgu.ru`; редиректы на другие хосты запрещены. `sesskey` читается из формы в момент действия и на диск не пишется.

## Полный цикл теста

Сначала изучите описание, материалы и лимиты и проверьте, нет ли уже открытой попытки. Старт расходует попытку и может включить таймер.

```bash
# 1. Чтение (GET): страница теста и вопросы уже открытой попытки
python -m do4_agent view quiz 4417
python -m do4_agent snapshot --cmid 4417 --attempt 123456 --output private/questions.json

# 2. Подготовка (локально): пустой план, который агент заполняет обоснованиями
python -m do4_agent plan private/questions.json --output private/plan.json
python -m do4_agent check-plan private/questions.json private/plan.json

# 3. Действия — только после явного разрешения и с флагом
python -m do4_agent start  --cmid 4417 --confirm-start
python -m do4_agent fill   --snapshot private/questions.json --plan private/plan.json --confirm-fill --wait
python -m do4_agent finish --snapshot private/questions.json --plan private/plan.json --confirm-finish --wait

# 4. Проверка результата (GET)
python -m do4_agent review --cmid 4417 --attempt 123456
```

Замените идентификаторы на свои. Существующую открытую попытку можно продолжить без `start`; повторную попытку не начинайте без отдельного разрешения.

В плане `selected` — **точные тексты** radio/checkbox-вариантов, `select_answers` и `text_answers` — ответы по именам полей из снимка, `note` — основание. Примеры — в [`examples/`](examples/README.md). `check-plan` проверяет структуру, полноту и неоднозначные подписи, но **не** правильность ответов.

<details>
<summary><b>Что делают start, fill и finish</b></summary>
<br/>

| Команда | Шаги | Останавливается, если |
|---|---|---|
| `start` | читает страницу теста, отправляет один POST старта, проходит стандартный preflight без ввода | есть открытая попытка, нет `sesskey`, preflight требует пароль или другие поля |
| `fill` | сверяет вопросы и варианты со снимком, отправляет ответы постранично и подтверждает их обратным чтением формы | план или снимок изменились, текст вопроса/варианта другой, radio-группа без ответа, сохранение не подтвердилось |
| `finish` | повторно проверяет все страницы, отправляет попытку один раз и открывает `review.php` | ответы не совпадают с планом, `attempt` в форме другой, после POST нет страницы просмотра |

`fill` не завершает попытку и не трогает ваши флаги вопросов. `finish` не делает повторный POST ни при каких ошибках.
</details>

<h2 id="предохранители"> 🛡 Предохранители</h2>

- **Флаг на каждое действие.** `--confirm-start`, `--confirm-fill`, `--confirm-finish` обязательны: без них команда не запускается, даже при верном cookie.
- **Один POST без повторов.** Сетевой timeout после POST оставляет результат неизвестным — команда так и говорит и **не** повторяет запрос. Сначала проверьте Moodle.
- **Сверка перед записью.** `fill` заново читает страницы и сравнивает вопросы, варианты и подписи со снимком; `finish` — сохранённые значения с планом.
- **Защита от чужих форм.** Проверяются `cmid`, `attempt` и путь формы; незнакомая разметка — остановка, а не догадка.
- **Попытка не «зависает» молча.** Если старт не подтвердился страницей попытки, инструмент просит проверить Moodle, а не начинать заново.

<h2 id="пауза-240-300-секунд"> ⏳ Пауза 240–300 секунд</h2>

Правило пользователя: от последнего изменения JSON со собранными вопросами до отправки должен пройти случайный минимум **240–300 секунд**. Значение выбирается при `snapshot`, `fill` и `finish` проверяют его по времени изменения файла. Без `--wait` команда сообщает остаток и останавливается; с `--wait` ждёт. Изменение снимка начинает отсчёт заново, а если файл подменили во время работы — POST отменяется. Ожидание локальное, часы Moodle не меняются.

<details>
<summary><b>Что именно проверяет check-plan</b></summary>
<br/>

| Проверка | Что означает |
|---|---|
| каждый `slot` ровно один раз | в плане нет пропусков и дублей вопросов |
| точный текст варианта | вариант встречается в снимке ровно один раз |
| по одному ответу на radio-группу | checkbox может требовать несколько |
| заполнены `select_answers` и `text_answers` | для каждого поля ровно одно значение |
| заполнен `note` | у каждого ответа есть обоснование |
| остаток паузы | считается от `mtime` файла снимка |

Ни один пункт не подтверждает правильность ответа. Эссе и свободные тексты заполняет пользователь.
</details>

## Проверка

```bash
python -m unittest discover -s tests -v
```

30 тестов на искусственном макете Moodle: разбор, старт с preflight, заполнение всех поддержанных типов, отправка, отказ при изменённом плане/снимке/вопросах и при сетевом сбое POST. Совместимость с реальной разметкой до4 тестами не гарантируется — спорные типы проверяйте вручную.

Файлы в `private/` игнорируются Git, но не шифруются. Перед публикацией проверяйте архив и коммиты на секреты и личные материалы — подробности в [`docs/security.md`](docs/security.md). Правила для агента — [`AGENTS.md`](AGENTS.md), практика работы с тестами — [`docs/quiz-guide.md`](docs/quiz-guide.md).

<details>
<summary><b>Графика витрины пересобирается из кода</b></summary>
<br/>

Баннеры, печати, бейджи, схема и колофон — это SVG, построенные скриптом без сторонних ассетов и без сети:

```bash
python3 tools/build-assets.py           # .github/assets/*.svg
node tools/render-png.mjs               # опционально: PNG-превью и social-preview.png
```

Цвета заданы CSS-переменными, поэтому картинки сами переключаются в тёмную тему GitHub; у анимаций есть неподвижная версия для `prefers-reduced-motion`. Правьте `tools/build-assets.py`, а не готовые файлы.
</details>

---

<div align="center">
  <img src=".github/assets/signature.svg" width="100%" alt="Читать курс, а не угадывать ответы. do4-agent — инструкции и инструменты по явному разрешению.">
</div>
