"""Read Moodle and prepare answer plans; intentionally contains no submission code."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from .client import ORIGIN, MoodleClient, MoodleError, validate_url
from .parse import parse_main, parse_questions

DEFAULT_COOKIE = Path.home() / ".do4-agent" / "cookie.txt"


def positive(value: str) -> int:
    try:
        result = int(value)
        if result > 0:
            return result
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Нужно положительное целое число.")


def html_get(client, url):
    response = client.get(url)
    try:
        text = response.text
        if "/login/index.php" in response.url or (
            'name="username"' in text and 'name="password"' in text
        ):
            raise MoodleError(
                "Получена страница входа. Пользователь должен обновить локальный cookie."
            )
        return text, response.url
    finally:
        response.close()


def write_json(path: Path, obj):
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite collected questions or user's draft by accident.
    try:
        with path.open("x", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
    except FileExistsError as exc:
        raise MoodleError(f"Файл уже существует: {path}. Выберите новое имя.") from exc


def read_json(path):
    try:
        with path.expanduser().open(encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        raise MoodleError(f"Не удалось прочитать JSON: {path}") from exc
    if not isinstance(data, dict):
        raise MoodleError("Ожидался JSON-объект.")
    return data


def inspect(client, args):
    routes = {
        "course": "/course/view.php",
        "section": "/course/section.php",
        "quiz": "/mod/quiz/view.php",
        "assign": "/mod/assign/view.php",
        "url": "/mod/url/view.php",
        "feedback": "/mod/feedback/view.php",
    }
    url = f"{ORIGIN}{routes[args.kind]}?{urlencode({'id': args.id})}"
    page, final = html_get(client, url)
    data = parse_main(page, final)
    print("# " + data["title"])
    print("\n" + data["text"])
    print("\n--- Ссылки на странице (секретные параметры удалены) ---")
    for item in data["links"]:
        print(f"{item['text']}: {item['url']}")


def snapshot(client, args):
    seen = {}
    pages = 0
    complete = False
    for number in range(args.max_pages):
        query = urlencode({"attempt": args.attempt, "cmid": args.cmid, "page": number})
        html, _ = html_get(client, f"{ORIGIN}/mod/quiz/attempt.php?{query}")
        found = parse_questions(html)
        fresh = [q for q in found if q["slot"] not in seen]
        if not fresh:
            if number == 0:
                raise MoodleError("Вопросы не найдены. Проверьте, что попытка открыта и доступна.")
            complete = True
            break
        for q in fresh:
            seen[q["slot"]] = q
        pages += 1
    if not complete:
        raise MoodleError(
            "Достигнут предел страниц до подтверждённого конца. "
            "Увеличьте --max-pages; файл не создан."
        )
    out = {
        "schema": 1,
        "cmid": args.cmid,
        "attempt": args.attempt,
        "pages_collected": pages,
        "collected_at_unix": int(time.time()),
        "minimum_wait_seconds": random.SystemRandom().randint(240, 300),
        "questions": sorted(seen.values(), key=lambda q: q["slot"]),
    }
    write_json(args.output, out)
    print(
        f"Собрано вопросов: {len(seen)}, страниц с новыми вопросами: {pages}. Файл: {args.output}"
    )
    print("Это локальная копия вопросов, не отправка. Учитывайте конфиденциальность.")


def build_plan(args):
    snapshot_data = read_json(args.snapshot)
    qs = snapshot_data.get("questions")
    if not isinstance(qs, list) or not qs:
        raise MoodleError("В снимке нет вопросов.")
    plan = {
        "schema": 1,
        "cmid": snapshot_data.get("cmid"),
        "attempt": snapshot_data.get("attempt"),
        "answers": [{"slot": q["slot"], "selected": [], "note": ""} for q in qs],
    }
    write_json(args.output, plan)
    print(
        "Пустой план создан:",
        args.output,
        "\nВыберите точные тексты вариантов и укажите основания в note.",
    )


def check_plan(args):
    snap = read_json(args.snapshot)
    plan = read_json(args.plan)
    if (snap.get("cmid"), snap.get("attempt")) != (plan.get("cmid"), plan.get("attempt")):
        raise MoodleError("План относится к другой попытке или тесту.")
    questions = snap.get("questions", [])
    answers = plan.get("answers", [])
    if not isinstance(questions, list) or not isinstance(answers, list):
        raise MoodleError("Неверный формат снимка или плана.")
    expected = {q.get("slot") for q in questions}
    slots = [a.get("slot") for a in answers if isinstance(a, dict)]
    if len(slots) != len(answers) or len(slots) != len(set(slots)) or set(slots) != expected:
        raise MoodleError("План должен содержать каждый slot ровно один раз.")
    problems = []
    for question, answer in (
        (q, next(a for a in answers if a["slot"] == q["slot"])) for q in questions
    ):
        slot = question["slot"]
        selected = answer.get("selected")
        if question.get("selects") or not question.get("options"):
            problems.append(
                f"Вопрос {slot}: тип требует ручной проверки "
                "(select, текст или отсутствие вариантов)."
            )
            continue
        choices = [o.get("text", "") for o in question["options"]]
        if (
            not isinstance(selected, list)
            or not selected
            or not all(isinstance(x, str) and x for x in selected)
        ):
            problems.append(f"Вопрос {slot}: не выбран ответ.")
            continue
        if len(selected) != len(set(selected)):
            problems.append(f"Вопрос {slot}: выбран одинаковый ответ несколько раз.")
        for selection in selected:
            count = choices.count(selection)
            if count != 1:
                problems.append(
                    f"Вопрос {slot}: точный текст встречается {count} раз: {selection!r}."
                )
        if any(o.get("type") == "radio" for o in question["options"]) and len(selected) != 1:
            problems.append(f"Вопрос {slot}: для radio нужен ровно один ответ.")
        note = answer.get("note")
        if not isinstance(note, str) or not note.strip():
            problems.append(f"Вопрос {slot}: укажите обоснование в note.")
    try:
        mtime = args.snapshot.stat().st_mtime
    except OSError as exc:
        raise MoodleError("Снимок вопросов недоступен.") from exc
    delay = snap.get("minimum_wait_seconds")
    if not isinstance(delay, int) or not 240 <= delay <= 300:
        raise MoodleError("Некорректный минимум ожидания в снимке.")
    elapsed = max(0, time.time() - mtime)
    remaining = max(0, int(delay - elapsed + 0.999))
    print(
        f"С момента изменения JSON: {int(elapsed)} с; "
        f"случайный минимум: {delay} с; осталось: {remaining} с."
    )
    if problems:
        print("\n".join("⚠ " + x for x in problems))
        return 1
    print("План прошёл проверку формата. Это не проверка правильности ответов и не отправка.")
    return 0


def download(client, args):
    url = validate_url(args.url)
    if "/pluginfile.php/" not in urlsplit(url).path:
        raise MoodleError("Скачивание разрешено только для вложений Moodle /pluginfile.php/.")
    path = args.output.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    limit = args.max_mb * 1024 * 1024
    response = client.get(url, stream=True)
    created = False
    try:
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" in content_type:
            raise MoodleError(
                "Вместо вложения получена HTML-страница; проверьте авторизацию и ссылку."
            )
        header = response.headers.get("Content-Length")
        if header and header.isdecimal() and int(header) > limit:
            raise MoodleError("Вложение превышает лимит размера.")
        try:
            f = path.open("xb")
        except FileExistsError as exc:
            raise MoodleError("Файл назначения уже существует; выберите другое имя.") from exc
        created = True
        size = 0
        with f:
            for chunk in response.iter_content(chunk_size=65536):
                size += len(chunk)
                if size > limit:
                    raise MoodleError("Вложение превысило лимит размера.")
                f.write(chunk)
        print(f"Сохранено: {path}, {size} байт. Проверьте тип файла перед открытием.")
    except Exception:
        if created:
            path.unlink(missing_ok=True)
        raise
    finally:
        response.close()


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Инструменты Moodle do4: чтение и подготовка, без отправки."
    )
    p.add_argument(
        "--cookie-file", type=Path, default=Path(os.environ.get("DO4_COOKIE_FILE", DEFAULT_COOKIE))
    )
    sub = p.add_subparsers(dest="command", required=True)
    show = sub.add_parser("view", help="Прочитать курс, раздел или элемент")
    show.add_argument("kind", choices=("course", "section", "quiz", "assign", "url", "feedback"))
    show.add_argument("id", type=positive)
    snap = sub.add_parser("snapshot", help="Собрать вопросы уже открытой попытки (GET)")
    snap.add_argument("--cmid", type=positive, required=True)
    snap.add_argument("--attempt", type=positive, required=True)
    snap.add_argument("--output", type=Path, required=True)
    snap.add_argument("--max-pages", type=positive, default=50)
    plan = sub.add_parser("plan", help="Создать пустой план ответов")
    plan.add_argument("snapshot", type=Path)
    plan.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("check-plan", help="Проверить точные варианты и выдержку")
    check.add_argument("snapshot", type=Path)
    check.add_argument("plan", type=Path)
    dl = sub.add_parser("download", help="Сохранить вложение Moodle, не перезаписывая файл")
    dl.add_argument("url")
    dl.add_argument("--output", type=Path, required=True)
    dl.add_argument("--max-mb", type=positive, default=25)
    args = p.parse_args(argv)
    try:
        if args.command == "plan":
            build_plan(args)
            return 0
        if args.command == "check-plan":
            return check_plan(args)
        client = MoodleClient(args.cookie_file)
        if args.command == "view":
            inspect(client, args)
        elif args.command == "snapshot":
            snapshot(client, args)
        elif args.command == "download":
            download(client, args)
        return 0
    except (MoodleError, OSError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
