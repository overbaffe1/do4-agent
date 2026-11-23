import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from do4_agent.__main__ import build_plan, check_plan, download, snapshot
from do4_agent.client import MoodleClient, MoodleError, parse_cookie, validate_url
from do4_agent.parse import parse_main, parse_questions

HTML = """<!doctype html><html><head><title>Учебный тест</title></head><body>
<main role="main"><script>var sesskey="TOPSECRET"</script>
<div class="que multichoice notyetanswered" id="question-123-1">
<div class="qtext"><p>Сколько будет два плюс два?</p></div>
<div class="answer"><div class="r0"><input type="radio" id="q123:1_answer0" name="q123:1_answer" value="1"><label for="q123:1_answer0"><p></p><p>Четыре</p></label></div>
<div class="r1"><input type="radio" id="q123:1_answer1" name="q123:1_answer" value="2"><label for="q123:1_answer1">Пять</label></div></div></div>
<input type="hidden" name="sesskey" value="TOPSECRET">
<a href="/mod/quiz/view.php?id=10&amp;sesskey=TOPSECRET">Открыть</a>
</main></body></html>"""


class ClientTests(unittest.TestCase):
    def test_parse_cookie(self):
        self.assertEqual(
            parse_cookie("Cookie: MoodleSession=abc123; MOODLEID1_=xyz; extra=x"),
            {"MoodleSession": "abc123", "MOODLEID1_": "xyz"},
        )

    def test_no_cookie(self):
        with self.assertRaises(MoodleError):
            parse_cookie("MOODLEID1_=abc")

    def test_header_injection(self):
        with self.assertRaises(MoodleError):
            parse_cookie("MoodleSession=abc\nCookie: wow")

    def test_valid_domain(self):
        self.assertEqual(
            validate_url("/course/section.php?id=1"), "https://do4.pskgu.ru/course/section.php?id=1"
        )

    def test_rejects_wrong_scheme_hosts_and_credentials(self):
        for url in [
            "https://do4.pskgu.ru.evil.example/",
            "https://evil.example/",
            "http://do4.pskgu.ru/",
            "https://user@do4.pskgu.ru/",
            "https://do4.pskgu.ru:444/",
        ]:
            with self.subTest(url=url), self.assertRaises(MoodleError):
                validate_url(url)

    def test_login_redirect_stops(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "cookie"
            f.write_text("MoodleSession=testvalue", encoding="utf8")
            c = MoodleClient(f)
            response = SimpleNamespace(
                is_redirect=True,
                is_permanent_redirect=False,
                headers={"Location": "/login/index.php"},
                close=lambda: None,
            )
            with patch.object(c.session, "get", return_value=response) as get:
                with self.assertRaises(MoodleError):
                    c.get("/course/view.php?id=1")
                self.assertEqual(get.call_count, 1)

    def test_external_redirect_stops(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "cookie"
            f.write_text("MoodleSession=testvalue", encoding="utf8")
            c = MoodleClient(f)
            response = SimpleNamespace(
                is_redirect=True,
                is_permanent_redirect=False,
                headers={"Location": "https://evil.example/"},
                close=lambda: None,
            )
            with patch.object(c.session, "get", return_value=response) as get:
                with self.assertRaises(MoodleError):
                    c.get("/course/view.php?id=1")
                self.assertEqual(get.call_count, 1)


class ParseTests(unittest.TestCase):
    def test_question_and_blank_first_paragraph(self):
        q = parse_questions(HTML)
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]["slot"], 1)
        self.assertEqual([o["text"] for o in q[0]["options"]], ["Четыре", "Пять"])
        self.assertEqual(q[0]["text"], "Сколько будет два плюс два?")

    def test_redacts_hidden_and_secret_url(self):
        page = parse_main(HTML, "https://do4.pskgu.ru/")
        self.assertNotIn("TOPSECRET", page["text"])
        self.assertNotIn("TOPSECRET", json.dumps(page["links"]))
        self.assertEqual(page["links"][0]["url"], "https://do4.pskgu.ru/mod/quiz/view.php?id=10")

    def test_matching_and_media_are_reported(self):
        data = '<div id="question-7-2" class="que match"><div class="qtext">Подберите <img alt="график" src="x"></div><select name="q7:2_sub0"><option value="0">Выберите</option><option value="1">Один</option></select></div>'
        q = parse_questions(data)[0]
        self.assertEqual(q["selects"][0]["options"], ["Один"])
        self.assertEqual(q["media"][0]["alt"], "график")

    def test_media_url_redacts_token_and_stays_on_do4(self):
        html = '<div id="question-7-2" class="que multichoice"><div class="qtext">Q</div><img src="/pluginfile.php/1/x.png?token=hidden&amp;forcedownload=1"><audio src="https://outside.example/audio.mp3"></audio></div>'
        media = parse_questions(html)[0]["media"]
        self.assertEqual(
            media[0]["url"], "https://do4.pskgu.ru/pluginfile.php/1/x.png?forcedownload=1"
        )
        self.assertNotIn("url", media[1])


class PlanTests(unittest.TestCase):
    def test_snapshot_plan_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            s, plan = Path(d) / "snapshot.json", Path(d) / "plan.json"
            response = SimpleNamespace(
                text=HTML, url="https://do4.pskgu.ru/mod/quiz/attempt.php", close=lambda: None
            )
            client = SimpleNamespace(get=lambda _: response)
            with redirect_stdout(io.StringIO()):
                snapshot(client, SimpleNamespace(attempt=200, cmid=100, output=s, max_pages=3))
                build_plan(SimpleNamespace(snapshot=s, output=plan))
                self.assertEqual(check_plan(SimpleNamespace(snapshot=s, plan=plan)), 1)
                p = json.loads(plan.read_text(encoding="utf8"))
                p["answers"][0].update(selected=["Четыре"], note="2+2=4")
                plan.write_text(json.dumps(p, ensure_ascii=False), encoding="utf8")
                self.assertEqual(check_plan(SimpleNamespace(snapshot=s, plan=plan)), 0)
            snap = json.loads(s.read_text(encoding="utf8"))
            self.assertTrue(240 <= snap["minimum_wait_seconds"] <= 300)
            self.assertNotIn("TOPSECRET", s.read_text(encoding="utf8"))
            with self.assertRaises(MoodleError):
                build_plan(SimpleNamespace(snapshot=s, output=plan))

    def test_unconfirmed_last_page_fails(self):
        with tempfile.TemporaryDirectory() as d:
            response = SimpleNamespace(
                text=HTML, url="https://do4.pskgu.ru/mod/quiz/attempt.php", close=lambda: None
            )
            client = SimpleNamespace(get=lambda _: response)
            target = Path(d) / "no.json"
            with self.assertRaises(MoodleError):
                snapshot(client, SimpleNamespace(attempt=2, cmid=1, output=target, max_pages=1))
            self.assertFalse(target.exists())

    def test_duplicate_option_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            s, p = Path(d) / "s.json", Path(d) / "p.json"
            snap = {
                "cmid": 1,
                "attempt": 2,
                "minimum_wait_seconds": 240,
                "questions": [
                    {
                        "slot": 1,
                        "selects": [],
                        "options": [
                            {"text": "Да", "type": "radio"},
                            {"text": "Да", "type": "radio"},
                        ],
                    }
                ],
            }
            plan = {
                "cmid": 1,
                "attempt": 2,
                "answers": [{"slot": 1, "selected": ["Да"], "note": "основание"}],
            }
            s.write_text(json.dumps(snap), encoding="utf8")
            p.write_text(json.dumps(plan), encoding="utf8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(check_plan(SimpleNamespace(snapshot=s, plan=p)), 1)

    def test_download_rejects_non_plugin(self):
        with self.assertRaises(MoodleError):
            download(
                None,
                SimpleNamespace(
                    url="https://do4.pskgu.ru/course/view.php?id=1", output=Path("x"), max_mb=1
                ),
            )

    def test_download_refuses_login_html(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "file.pdf"
            r = SimpleNamespace(headers={"Content-Type": "text/html"}, close=lambda: None)
            c = SimpleNamespace(get=lambda *a, **kw: r)
            with self.assertRaises(MoodleError):
                download(
                    c,
                    SimpleNamespace(
                        url="https://do4.pskgu.ru/pluginfile.php/1/file.pdf", output=path, max_mb=1
                    ),
                )
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
