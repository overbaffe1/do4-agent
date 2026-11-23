"""Extract Moodle text and quiz questions without keeping hidden session keys."""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

SENSITIVE_KEYS = {"sesskey", "token", "access_token", "apikey", "password", "fbzx"}


def clean(s: str) -> str:
    return " ".join(s.split())


def safe_url(base: str, value: str) -> str:
    p = urlsplit(urljoin(base, value))
    query = [
        (k, v)
        for k, v in parse_qsl(p.query, keep_blank_values=True)
        if k.lower() not in SENSITIVE_KEYS
    ]
    host = p.hostname or ""
    if p.port:
        host += f":{p.port}"
    return urlunsplit((p.scheme, host, p.path, urlencode(query), ""))


def parse_main(html: str, base: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup.select("script, style, nav, footer, header"):
        t.decompose()
    main = soup.select_one('[role="main"]') or soup.select_one("#region-main") or soup.body or soup
    # Avoid spilling hidden input values, such as sesskey, into reports.
    for field in main.select('input[type="hidden"]'):
        field.decompose()
    links = []
    seen = set()
    for a in main.select("a[href]"):
        url = safe_url(base, a["href"])
        label = clean(a.get_text(" ", strip=True))
        key = (label, url)
        if label and url and key not in seen and url.startswith(("https://", "http://")):
            links.append({"text": label, "url": url})
            seen.add(key)
    return {
        "title": clean(soup.title.get_text(" ", strip=True)) if soup.title else "",
        "text": main.get_text("\n", strip=True),
        "links": links,
    }


def _label(node, question, input_id: str) -> str:
    if input_id:
        for label in question.find_all("label"):
            if label.get("for") == input_id:
                return clean(label.get_text(" ", strip=True))
    label = node.find_parent("label")
    if label:
        return clean(label.get_text(" ", strip=True))
    parent = node.find_parent(class_=re.compile(r"(^|\s)(r0|r1|answer-option|flex-fill)(\s|$)"))
    return clean(parent.get_text(" ", strip=True)) if parent else ""


def parse_questions(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    questions = []
    for div in soup.select("div.que[id]"):
        match = re.fullmatch(r"question-(\d+)-(\d+)", div.get("id", ""))
        if not match:
            continue
        slot = int(match.group(2))
        classes = [
            x
            for x in div.get("class", [])
            if x
            not in ("que", "complete", "notyetanswered", "correct", "incorrect", "partiallycorrect")
        ]
        qtext = div.select_one(".qtext")
        options = []
        for inp in div.select('input[type="radio"], input[type="checkbox"]'):
            if inp.get("disabled") is not None:
                continue
            label = _label(inp, div, inp.get("id", ""))
            if not label:
                # Fail closed later: an unlabeled option stays visible and cannot be
                # chosen on a guess.
                label = ""
            options.append({"text": label, "type": inp.get("type", "").lower()})
        selects = []
        for select in div.select("select"):
            values = [
                clean(o.get_text(" ", strip=True))
                for o in select.select("option")
                if o.get("value", "") not in ("", "0")
            ]
            selects.append({"options": values})
        media = []
        for node in div.select("img[alt], audio, video"):
            if node.name == "img":
                media.append({"type": "image", "alt": node.get("alt", "")})
            else:
                media.append({"type": node.name})
        questions.append(
            {
                "slot": slot,
                "type": classes[0] if classes else "unknown",
                "text": clean(qtext.get_text(" ", strip=True)) if qtext else "",
                "options": options,
                "selects": selects,
                "media": media,
            }
        )
    return questions
