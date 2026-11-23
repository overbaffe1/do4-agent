import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from do4_agent.__main__ import main
from do4_agent.client import MoodleClient, MoodleError
from do4_agent.parse import parse_questions
from do4_agent.quiz import (
    fill_answers,
    finish_attempt,
    plan_problems,
    start_attempt,
    verify_page,
    wait_for_snapshot,
)

BASE = "https://do4.pskgu.ru"


class Response:
    def __init__(self, text="", url="", status_code=200, headers=None):
        self.text = text
        self.url = url
        self.status_code = status_code
        self.headers = headers or {}

    def close(self):
        pass


class FakeMoodle:
    def __init__(self):
        self.state = {}
        self.posts = []
        self.finished = False
        self.changed = False

    def page(self, number):
        def checked(name, value):
            return " checked" if self.state.get(name) == value else ""

        def selected(name, value):
            return " selected" if self.state.get(name) == value else ""

        if number == 0:
            label_b = "Изменённый" if self.changed else "Красный"
            c1 = checked("q300:1_answer", "7")
            c2 = checked("q300:1_answer", "9")
            c3 = checked("q300:2_choice0", "1")
            c4 = checked("q300:2_choice1", "1")
            c5 = checked("q300:2_choice2", "1")
            text = f"""<div id="question-300-1" class="que multichoice notyetanswered"><div class="qtext">Цвет?</div>
            <input type="hidden" name="q300:1_:sequencecheck" value="1">
            <input type="radio" name="q300:1_answer" id="q300:1_a" value="7"{c1}><label for="q300:1_a"><p></p><p>Синий</p></label>
            <input type="radio" name="q300:1_answer" id="q300:1_b" value="9"{c2}><label for="q300:1_b">{label_b}</label></div>
            <div id="question-300-2" class="que multichoice notyetanswered"><div class="qtext">Выберите два</div>
            <input type="hidden" name="q300:2_:sequencecheck" value="1">
            <input type="checkbox" name="q300:2_choice0" id="q300:2_a" value="1"{c3}><label for="q300:2_a">Один</label>
            <input type="checkbox" name="q300:2_choice1" id="q300:2_b" value="1"{c4}><label for="q300:2_b">Два</label>
            <input type="checkbox" name="q300:2_choice2" id="q300:2_c" value="1"{c5}><label for="q300:2_c">Три</label></div>"""
        else:
            s1 = selected("q300:3_sub1", "12")
            s2 = selected("q300:3_sub1", "34")
            t1 = self.state.get("q300:4_answer", "")
            text = f"""<div id="question-300-3" class="que match notyetanswered"><div class="qtext">Сопоставьте</div>
            <input type="hidden" name="q300:3_:sequencecheck" value="1"><table><tr><td class="text">Собака</td><td class="control"><select name="q300:3_sub1">
            <option value="0">Выбрать</option><option value="12"{s1}>Кот</option><option value="34"{s2}>Пёс</option></select></td></tr></table></div>
            <div id="question-300-4" class="que shortanswer notyetanswered"><div class="qtext">Введите число</div>
            <input type="hidden" name="q300:4_:sequencecheck" value="1"><input type="text" name="q300:4_answer" value="{t1}"></div>"""
        return f"""<html><body><form method="post" action="/mod/quiz/processattempt.php?cmid=100" id="responseform">
        <input type="hidden" name="sesskey" value="fake-session-key"><input type="hidden" name="attempt" value="200"><input type="hidden" name="cmid" value="100">{text}</form></body></html>"""

    def get(self, url):
        p = urlsplit(url)
        q = parse_qs(p.query)
        if p.path.endswith("/view.php"):
            return Response(
                '<form method="post" action="/mod/quiz/startattempt.php"><input type="hidden" name="cmid" value="100"><input type="hidden" name="sesskey" value="fake-session-key"></form>',
                url,
            )
        if p.path.endswith("/attempt.php"):
            n = int(q.get("page", ["0"])[0])
            return Response(self.page(min(n, 1)), url)
        if p.path.endswith("/summary.php"):
            return Response(
                '<form method="post" action="/mod/quiz/processattempt.php"><input type="hidden" name="sesskey" value="fake-session-key"><input type="hidden" name="attempt" value="200"></form>',
                url,
            )
        if p.path.endswith("/review.php"):
            return Response('<main role="main">Состояние: Завершено. Оценка 4 из 4</main>', url)
        raise AssertionError(p.path)

    def post(self, url, data, referer):
        self.posts.append((url, dict(data)))
        if urlsplit(url).path.endswith("/startattempt.php"):
            return Response(
                self.page(0), BASE + "/mod/quiz/attempt.php?attempt=200&cmid=100&page=0"
            )
        if data.get("finishattempt") == "1":
            self.finished = True
            return Response("", BASE + "/mod/quiz/review.php?attempt=200&cmid=100")
        self.state.update(
            {
                k: str(v)
                for k, v in data.items()
                if k.startswith("q300:") and "sequencecheck" not in k
            }
        )
        return Response(
            "", BASE + "/mod/quiz/attempt.php?attempt=200&cmid=100&page=" + data["thispage"]
        )


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "questions.json"
        self.client = FakeMoodle()
        qs = parse_questions(self.client.page(0)) + parse_questions(self.client.page(1))
        self.snap = {
            "schema": 1,
            "cmid": 100,
            "attempt": 200,
            "pages_collected": 2,
            "minimum_wait_seconds": 240,
            "questions": qs,
        }
        self.plan = {
            "cmid": 100,
            "attempt": 200,
            "answers": [
                {
                    "slot": 1,
                    "selected": ["Синий"],
                    "select_answers": {},
                    "text_answers": {},
                    "note": "пример",
                },
                {
                    "slot": 2,
                    "selected": ["Один", "Три"],
                    "select_answers": {},
                    "text_answers": {},
                    "note": "пример",
                },
                {
                    "slot": 3,
                    "selected": [],
                    "select_answers": {"q300:3_sub1": "Пёс"},
                    "text_answers": {},
                    "note": "пример",
                },
                {
                    "slot": 4,
                    "selected": [],
                    "select_answers": {},
                    "text_answers": {"q300:4_answer": "42"},
                    "note": "пример",
                },
            ],
        }
        self.path.write_text(json.dumps(self.snap), encoding="utf8")
        # Controlled local fixture simulates a file collected long ago; no Moodle clocks are touched.
        past = time.time() - 301
        os.utime(self.path, (past, past))

    def tearDown(self):
        self.temp.cleanup()

    def test_start_one_attempt(self):
        self.assertEqual(start_attempt(self.client, 100), 200)
        self.assertEqual(len(self.client.posts), 1)

    def test_start_refuses_existing_attempt(self):
        c = FakeMoodle()
        c.get = lambda url: Response(
            '<a href="/mod/quiz/attempt.php?attempt=200">Continue</a>', url
        )
        with self.assertRaises(MoodleError):
            start_attempt(c, 100)
        self.assertFalse(c.posts)

    def test_start_confirms_standard_preflight_once(self):
        c = FakeMoodle()
        original = c.post

        def post(url, data, referer):
            if not c.posts:
                c.posts.append((url, dict(data)))
                html = '<form id="mod_quiz_preflight_form" method="post" action="/mod/quiz/startattempt.php"><input type="hidden" name="sesskey" value="fake"><input type="submit" name="submitbutton" value="Start"></form>'
                return Response(html, BASE + "/mod/quiz/startattempt.php")
            return original(url, data, referer)

        c.post = post
        self.assertEqual(start_attempt(c, 100), 200)
        self.assertEqual(len(c.posts), 2)

    def test_preflight_password_does_not_guess(self):
        c = FakeMoodle()

        def post(url, data, referer):
            c.posts.append((url, dict(data)))
            return Response(
                '<form id="mod_quiz_preflight_form" method="post" action="/mod/quiz/startattempt.php"><input type="hidden" name="sesskey" value="fake"><input type="password" name="quizpassword"></form>',
                BASE + "/mod/quiz/startattempt.php",
            )

        c.post = post
        with self.assertRaises(MoodleError):
            start_attempt(c, 100)
        self.assertEqual(len(c.posts), 1)

    def test_save_multiple_types_and_submit(self):
        self.assertEqual(plan_problems(self.snap, self.plan), [])
        with redirect_stdout(io.StringIO()) as output:
            fill_answers(self.client, self.snap, self.plan, self.path, False)
            self.assertFalse(self.client.finished)
            self.assertEqual(self.client.state["q300:1_answer"], "7")
            self.assertEqual(
                [self.client.state[f"q300:2_choice{i}"] for i in range(3)], ["1", "0", "1"]
            )
            self.assertEqual(self.client.state["q300:3_sub1"], "34")
            self.assertEqual(self.client.state["q300:4_answer"], "42")
            finish_attempt(self.client, self.snap, self.plan, self.path, False)
        self.assertTrue(self.client.finished)
        self.assertEqual(len(self.client.posts), 3)
        self.assertIn("Отправка подтверждена", output.getvalue())
        self.assertIn("Оценка 4 из 4", output.getvalue())
        self.assertNotIn("fake-session-key", output.getvalue())

    def test_missing_answer_controls_do_not_pass_verification(self):
        html = self.client.page(0).replace('type="radio"', 'type="hidden"')
        self.assertFalse(verify_page(html, self.snap["questions"][:2], self.plan))

    def test_changed_plan_fails_before_post(self):
        p = Path(self.temp.name) / "plan.json"
        p.write_text("{}", encoding="utf8")
        with self.assertRaises(MoodleError):
            fill_answers(self.client, self.snap, self.plan, self.path, False, p)
        self.assertEqual(self.client.posts, [])

    def test_changed_question_fails_before_post(self):
        self.client.changed = True
        with self.assertRaises(MoodleError):
            fill_answers(self.client, self.snap, self.plan, self.path, False)
        self.assertEqual(self.client.posts, [])

    def test_wait_enforced_before_post(self):
        self.path.touch()
        with self.assertRaises(MoodleError):
            fill_answers(self.client, self.snap, self.plan, self.path, False)
        self.assertEqual(self.client.posts, [])

    def test_modified_snapshot_fails(self):
        changed = dict(self.snap)
        changed["cmid"] = 101
        self.path.write_text(json.dumps(changed), encoding="utf8")
        with self.assertRaises(MoodleError):
            wait_for_snapshot(self.path, self.snap, False)

    def test_finish_fails_when_unsaved(self):
        with self.assertRaises(MoodleError):
            finish_attempt(self.client, self.snap, self.plan, self.path, False)
        self.assertEqual(self.client.posts, [])

    def test_actions_require_confirm_flags(self):
        for args in [
            ["start", "--cmid", "100"],
            ["fill", "--snapshot", "a", "--plan", "b"],
            ["finish", "--snapshot", "a", "--plan", "b"],
        ]:
            with redirect_stdout(io.StringIO()), patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit):
                    main(args)


class NetworkTests(unittest.TestCase):
    def test_post_does_not_retry_after_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            import requests

            f = Path(d) / "cookie"
            f.write_text("MoodleSession=testvalue", encoding="utf8")
            c = MoodleClient(f)
            with patch.object(c.session, "post", side_effect=requests.Timeout) as post:
                with self.assertRaisesRegex(MoodleError, "Результат неизвестен"):
                    c.post(
                        "/mod/quiz/startattempt.php", {}, referer=BASE + "/mod/quiz/view.php?id=1"
                    )
                self.assertEqual(post.call_count, 1)

    def test_post_does_not_follow_307_with_another_post(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "cookie"
            f.write_text("MoodleSession=testvalue", encoding="utf8")
            c = MoodleClient(f)
            r = Response(
                "",
                BASE + "/mod/quiz/startattempt.php",
                307,
                {"Location": "/mod/quiz/startattempt.php"},
            )
            with patch.object(c.session, "post", return_value=r) as post:
                with self.assertRaises(MoodleError):
                    c.post(
                        "/mod/quiz/startattempt.php", {}, referer=BASE + "/mod/quiz/view.php?id=1"
                    )
                self.assertEqual(post.call_count, 1)


if __name__ == "__main__":
    unittest.main()
