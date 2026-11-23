"""Explicit Moodle quiz operations. No credentials or sesskeys are written to disk."""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup

from .client import ORIGIN, MoodleError, validate_url
from .parse import _label, clean, parse_questions


def body(response):
    try:
        text, url = response.text, response.url
        if "/login/" in url or ('name="username"' in text and 'name="password"' in text):
            raise MoodleError("Сессия Moodle истекла; обновите локальный файл cookie.")
        return text, url
    finally:
        response.close()


def get_html(client, url):
    return body(client.get(url))


def hidden_fields(form):
    return {
        x["name"]: x.get("value", "")
        for x in form.select('input[type="hidden"][name]')
        if not x.has_attr("disabled")
    }


def find_form(html, suffix):
    soup = BeautifulSoup(html, "html.parser")
    for form in soup.find_all("form"):
        action = urljoin(ORIGIN + "/", form.get("action", ""))
        try:
            action = validate_url(action)
        except MoodleError:
            continue
        if urlsplit(action).path == suffix:
            if form.get("method", "get").lower() != "post":
                raise MoodleError("Неожиданный метод формы Moodle; проверьте вручную.")
            return form, action
    raise MoodleError("Не найдена ожидаемая форма Moodle; проверьте страницу вручную.")


def attempt_id(url):
    p = urlsplit(url)
    if p.path != "/mod/quiz/attempt.php":
        return None
    found = parse_qs(p.query).get("attempt", [])
    return int(found[0]) if len(found) == 1 and found[0].isdigit() else None


def start_attempt(client, cmid):
    """Explicitly start one new attempt, handling standard no-password preflight."""
    view = f'{ORIGIN}/mod/quiz/view.php?{urlencode({"id": cmid})}'
    html, _ = get_html(client, view)
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.select("a[href]"):
        target = urljoin(view, link["href"])
        if attempt_id(target):
            raise MoodleError(
                "На странице есть ссылка на открытую попытку. Проверьте её до создания новой."
            )
    form, action = find_form(html, "/mod/quiz/startattempt.php")
    fields = hidden_fields(form)
    if fields.get("cmid") not in (None, "", str(cmid)):
        raise MoodleError("Идентификатор теста в форме не совпал.")
    if not fields.get("sesskey"):
        raise MoodleError("В форме старта нет sesskey; остановка без POST.")
    fields["cmid"] = str(cmid)
    fields["confirm"] = "1"
    page, final = body(client.post(action, fields, referer=view))
    found = attempt_id(final)
    if found:
        return found
    soup = BeautifulSoup(page, "html.parser")
    pre = soup.select_one("form#mod_quiz_preflight_form")
    if pre is None:
        raise MoodleError(
            "Результат запуска не подтверждён. Проверьте попытки Moodle, не повторяя старт."
        )
    if any(
        x.get("type", "text").lower() not in ("hidden", "submit", "button")
        for x in pre.select("input")
    ) or pre.select("select, textarea"):
        raise MoodleError(
            "Preflight требует дополнительного ввода. "
            "Проверьте его вручную; попытка могла начаться."
        )
    pre_action = validate_url(urljoin(final, pre.get("action", "")))
    if (
        urlsplit(pre_action).path != "/mod/quiz/startattempt.php"
        or pre.get("method", "get").lower() != "post"
    ):
        raise MoodleError("Неожиданная форма preflight. Проверьте Moodle вручную.")
    fields = hidden_fields(pre)
    if not fields.get("sesskey"):
        raise MoodleError("Не найден sesskey preflight; проверьте Moodle вручную.")
    submit = pre.select_one('input[type="submit"][name], button[type="submit"][name]')
    if submit:
        fields[submit["name"]] = submit.get("value", "")
    page, final = body(client.post(pre_action, fields, referer=final))
    found = attempt_id(final)
    if not found:
        raise MoodleError("Запуск не подтверждён. Проверьте попытки Moodle перед повтором.")
    return found


def plan_problems(snap, plan):
    problems = []
    if (snap.get("cmid"), snap.get("attempt")) != (plan.get("cmid"), plan.get("attempt")):
        return ["План относится к другой попытке или тесту."]
    questions, answers = snap.get("questions"), plan.get("answers")
    if not isinstance(questions, list) or not questions or not isinstance(answers, list):
        return ["Неверный формат снимка или плана."]
    try:
        expected = {q["slot"] for q in questions}
        slots = [a["slot"] for a in answers]
        if (
            len(expected) != len(questions)
            or len(slots) != len(set(slots))
            or set(slots) != expected
        ):
            return ["План должен содержать каждый slot ровно один раз."]
    except (KeyError, TypeError):
        return ["Некорректные номера вопросов."]
    for q in questions:
        slot = q["slot"]
        a = next(x for x in answers if x["slot"] == slot)
        options = q.get("options", [])
        selects = q.get("selects", [])
        texts = q.get("texts", [])
        if q.get("type") == "essay":
            problems.append(f"Вопрос {slot}: эссе заполняет пользователь.")
            continue
        if not options and not selects and not texts:
            if q.get("type") != "description":
                problems.append(f"Вопрос {slot}: неподдерживаемый тип или отсутствуют элементы.")
            continue
        selected = a.get("selected", [])
        if not isinstance(selected, list) or not all(isinstance(x, str) and x for x in selected):
            problems.append(f"Вопрос {slot}: selected должен быть списком непустых строк.")
            continue
        if len(selected) != len(set(selected)):
            problems.append(f"Вопрос {slot}: выбран одинаковый вариант дважды.")
        labels = [o.get("text", "") for o in options]
        if options and not selected:
            problems.append(f"Вопрос {slot}: не выбран ответ.")
        for choice in selected:
            count = labels.count(choice)
            if count != 1:
                problems.append(
                    f"Вопрос {slot}: текст варианта встречается {count} раз: {choice!r}."
                )
        radio_groups = defaultdict(list)
        for option in options:
            if not option.get("field") or not option.get("text"):
                problems.append(f"Вопрос {slot}: у варианта нет имени поля или подписи.")
            if option.get("type") == "radio":
                radio_groups[option.get("field")].append(option.get("text"))
        for labels_in_group in radio_groups.values():
            if sum(x in selected for x in labels_in_group) != 1:
                problems.append(f"Вопрос {slot}: для каждой группы radio нужен один вариант.")
        for key, elements in [("select_answers", selects), ("text_answers", texts)]:
            values = a.get(key, {})
            if not isinstance(values, dict):
                problems.append(f"Вопрос {slot}: {key} должен быть объектом.")
                continue
            fields = [x.get("field") for x in elements]
            if (
                len(fields) != len(set(fields))
                or any(not f for f in fields)
                or set(values) != set(fields)
            ):
                problems.append(f"Вопрос {slot}: {key} должен содержать все поля ровно один раз.")
                continue
            for elem in elements:
                value = values[elem["field"]]
                if not isinstance(value, str) or not value.strip():
                    problems.append(f'Вопрос {slot}: пустой ответ в {elem["field"]}.')
                elif key == "select_answers" and elem.get("options", []).count(value) != 1:
                    problems.append(f"Вопрос {slot}: ответ select отсутствует или неоднозначен.")
        note = a.get("note")
        if not isinstance(note, str) or not note.strip():
            problems.append(f"Вопрос {slot}: укажите обоснование в note.")
    return problems


def remaining(snapshot_path: Path, snap):
    delay = snap.get("minimum_wait_seconds")
    if not isinstance(delay, int) or isinstance(delay, bool) or not 240 <= delay <= 300:
        raise MoodleError("Некорректный случайный минимум ожидания в снимке.")
    try:
        mtime = snapshot_path.expanduser().stat().st_mtime
    except OSError as exc:
        raise MoodleError("Файл вопросов недоступен.") from exc
    return max(0.0, delay - max(0.0, time.time() - mtime))


def wait_for_snapshot(snapshot_path, snap, wait):
    while True:
        try:
            on_disk = json.loads(snapshot_path.expanduser().read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MoodleError("Не удалось проверить снимок вопросов.") from exc
        if on_disk != snap:
            raise MoodleError(
                "Снимок вопросов изменился после загрузки; "
                "проверьте новый план и повторите ожидание."
            )
        seconds = remaining(snapshot_path, snap)
        if seconds <= 0:
            return
        if not wait:
            raise MoodleError(
                f"Ожидание ещё {int(seconds + .999)} с. Повторите позже или используйте --wait."
            )
        print(f"Ожидание: {int(seconds + .999)} с", flush=True)
        time.sleep(min(seconds, 10))


def attempt_page(client, cmid, attempt, number):
    return get_html(
        client,
        f"{ORIGIN}/mod/quiz/attempt.php?"
        f'{urlencode({"attempt": attempt, "cmid": cmid, "page": number})}',
    )


def collect_pages(client, snap):
    pages = []
    seen = set()
    cmid, attempt = snap["cmid"], snap["attempt"]
    count = snap.get("pages_collected")
    if not isinstance(count, int) or count < 1 or count > 500:
        raise MoodleError("Некорректное число страниц в снимке.")
    for i in range(count):
        html, url = attempt_page(client, cmid, attempt, i)
        if attempt_id(url) != attempt:
            raise MoodleError("Moodle вернул не страницу нужной открытой попытки.")
        qs = parse_questions(html)
        fresh = [q for q in qs if q["slot"] not in seen]
        if not fresh:
            raise MoodleError("Структура страниц изменилась; пересоберите снимок.")
        seen.update(q["slot"] for q in fresh)
        pages.append((i, html, url, fresh))
    actual = {q["slot"]: q for _, _, _, qs in pages for q in qs}
    expected = {q["slot"]: q for q in snap["questions"]}
    if actual != expected:
        raise MoodleError(
            "Вопросы или варианты изменились после снимка; пересоберите его и проверьте план."
        )
    html, url = attempt_page(client, cmid, attempt, count)
    if any(q["slot"] not in seen for q in parse_questions(html)):
        raise MoodleError("Обнаружены новые вопросы за пределами снимка; пересоберите его.")
    return pages


def prepare_page(html, page_url, number, questions, snap, plan):
    form, action = find_form(html, "/mod/quiz/processattempt.php")
    # Do not change the user's question flags while saving answers.
    data = {k: v for k, v in hidden_fields(form).items() if "flagged" not in k}
    for key, want in [("attempt", snap["attempt"]), ("cmid", snap["cmid"])]:
        if data.get(key) not in (None, "", str(want)):
            raise MoodleError("Попытка или cmid формы не совпадают.")
    if not data.get("sesskey"):
        raise MoodleError("В форме ответов нет sesskey; запись отменена.")
    data.update(
        {
            "attempt": str(snap["attempt"]),
            "cmid": str(snap["cmid"]),
            "thispage": str(number),
            "nextpage": str(number),
            "slots": ",".join(str(q["slot"]) for q in questions),
            "timeup": "0",
        }
    )
    data.pop("finishattempt", None)
    soup = BeautifulSoup(html, "html.parser")
    answers = {x["slot"]: x for x in plan["answers"]}
    for q in questions:
        slot = q["slot"]
        answer = answers[slot]
        div = soup.find("div", id=re.compile(rf"^question-\d+-{slot}$"))
        if not div:
            raise MoodleError(f"Не найден блок вопроса {slot}.")
        selected = answer.get("selected", [])
        for inp in div.select('input[type="radio"], input[type="checkbox"]'):
            name = inp.get("name", "")
            if (
                not re.fullmatch(rf"q\d+:{slot}_.+", name)
                or "flagged" in name
                or inp.has_attr("disabled")
            ):
                continue
            if inp.get("type") == "radio" and inp.get("value") == "-1":
                continue
            label = _label(inp, div, inp.get("id", ""))
            if inp.get("type") == "checkbox":
                data[name] = inp.get("value", "1") if label in selected else "0"
            elif label in selected:
                data[name] = inp.get("value", "")
        for select in div.select("select[name]"):
            name = select["name"]
            desired = answer.get("select_answers", {}).get(name)
            if desired is None:
                continue
            matches = [
                o
                for o in select.find_all("option")
                if clean(o.get_text(" ", strip=True)) == desired
                and o.get("value", "") not in ("", "0")
            ]
            if len(matches) != 1:
                raise MoodleError(f"Неоднозначный select в вопросе {slot}.")
            data[name] = matches[0]["value"]
        for name, value in answer.get("text_answers", {}).items():
            data[name] = value
    return action, data, page_url


def verify_page(html, questions, plan):
    current = {q["slot"]: q for q in parse_questions(html)}
    if any(current.get(q["slot"]) != q for q in questions):
        return False
    soup = BeautifulSoup(html, "html.parser")
    answers = {x["slot"]: x for x in plan["answers"]}
    for q in questions:
        slot = q["slot"]
        answer = answers[slot]
        div = soup.find("div", id=re.compile(rf"^question-\d+-{slot}$"))
        if not div:
            return False
        for inp in div.select('input[type="radio"], input[type="checkbox"]'):
            name = inp.get("name", "")
            if (
                not re.fullmatch(rf"q\d+:{slot}_.+", name)
                or "flagged" in name
                or inp.get("value") == "-1"
            ):
                continue
            label = _label(inp, div, inp.get("id", ""))
            if bool(inp.has_attr("checked")) != (label in answer.get("selected", [])):
                return False
        for field, value in answer.get("select_answers", {}).items():
            el = div.find("select", attrs={"name": field})
            chosen = el.find("option", selected=True) if el else None
            if not chosen or clean(chosen.get_text(" ", strip=True)) != value:
                return False
        for field, value in answer.get("text_answers", {}).items():
            el = div.find("input", attrs={"name": field})
            if not el or el.get("value", "") != value:
                return False
    return True


def assert_plan_unchanged(plan_path, plan):
    if plan_path is None:
        return
    try:
        current = json.loads(plan_path.expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MoodleError("Не удалось проверить файл плана.") from exc
    if current != plan:
        raise MoodleError("План изменился после загрузки; проверьте его заново перед POST.")


def fill_answers(client, snap, plan, snapshot_path, wait, plan_path=None):
    problems = plan_problems(snap, plan)
    if problems:
        raise MoodleError("\n".join(problems))
    wait_for_snapshot(snapshot_path, snap, wait)
    pages = collect_pages(client, snap)
    prepared = [prepare_page(html, url, n, qs, snap, plan) for n, html, url, qs in pages]
    wait_for_snapshot(snapshot_path, snap, wait)
    for (action, data, referer), (n, _, _, qs) in zip(prepared, pages, strict=True):
        wait_for_snapshot(snapshot_path, snap, wait)
        assert_plan_unchanged(plan_path, plan)
        body(client.post(action, data, referer=referer))
        html, url = attempt_page(client, snap["cmid"], snap["attempt"], n)
        if attempt_id(url) != snap["attempt"] or not verify_page(html, qs, plan):
            raise MoodleError(
                f"Не удалось подтвердить сохранение страницы {n}. "
                "Проверьте Moodle; не повторяйте автоматически."
            )
        print(f"Страница {n}: ответы сохранены и проверены.")
    print("Ответы сохранены; попытка не завершена.")


def finish_attempt(client, snap, plan, snapshot_path, wait, plan_path=None):
    problems = plan_problems(snap, plan)
    if problems:
        raise MoodleError("\n".join(problems))
    wait_for_snapshot(snapshot_path, snap, wait)
    pages = collect_pages(client, snap)
    for n, html, _, qs in pages:
        if not verify_page(html, qs, plan):
            raise MoodleError(f"Ответы страницы {n} не совпадают с планом; завершение отменено.")
    summary = (
        f"{ORIGIN}/mod/quiz/summary.php?"
        f'{urlencode({"attempt": snap["attempt"], "cmid": snap["cmid"]})}'
    )
    html, url = get_html(client, summary)
    if urlsplit(url).path != "/mod/quiz/summary.php":
        raise MoodleError("Не получена сводка открытой попытки.")
    form, action = find_form(html, "/mod/quiz/processattempt.php")
    data = hidden_fields(form)
    if not data.get("sesskey") or data.get("attempt") != str(snap["attempt"]):
        raise MoodleError("Форма завершения относится к другой попытке или отсутствует sesskey.")
    data.update(
        {
            "attempt": str(snap["attempt"]),
            "cmid": str(snap["cmid"]),
            "finishattempt": "1",
            "timeup": "0",
            "slots": "",
        }
    )
    wait_for_snapshot(snapshot_path, snap, wait)
    assert_plan_unchanged(plan_path, plan)
    _, final = body(client.post(action, data, referer=url))
    if urlsplit(final).path != "/mod/quiz/review.php":
        raise MoodleError(
            "Отправка не подтверждена страницей просмотра. "
            "Проверьте Moodle перед любым повтором."
        )
    review = (
        f"{ORIGIN}/mod/quiz/review.php?"
        f'{urlencode({"attempt": snap["attempt"], "cmid": snap["cmid"]})}'
    )
    html, checked_url = get_html(client, review)
    checked = urlsplit(checked_url)
    if checked.path != "/mod/quiz/review.php" or parse_qs(checked.query).get("attempt") != [
        str(snap["attempt"])
    ]:
        raise MoodleError(
            "Проверка результата не подтвердила нужную попытку; посмотрите Moodle вручную."
        )
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one('[role="main"]') or soup.select_one("#region-main") or soup
    for x in main.select("script, style, form"):
        x.decompose()
    print("Отправка подтверждена страницей просмотра. Проверьте оценку и статус попытки в Moodle:")
    print(main.get_text("\n", strip=True)[:10000])
