#!/usr/bin/env python3
"""학습 노트(마크다운) → '환평준비' 탭 표시용 JSON 사본 생성. 원본은 읽기만 한다.

이 저장소는 공개라서 학습 자료·일정은 여기에 두지 않는다. 결과는 저장소 밖
(기본 ~/.asuradb-eia)에 쓰고, 개발 서버(vite.config.ts 의 eiaStudyDev)가 그 폴더를 읽는다.

    EIA_VAULT="<노트 폴더>" python3 scripts/build_eia_study.py [--out DIR] [--upload]

--upload 는 결과를 비공개 버킷 eia-study 에 올린다(배포본이 읽는 곳). 접속 정보는 환경변수나
--env 로 지정한 .env 의 SUPABASE_URL · SUPABASE_SERVICE_KEY 를 쓴다.
음원은 올리지 않는다. 노트 폴더가 구글 드라이브에 있으므로 드라이브 파일 주소만 study.json 에 적는다.

원본 형식이 바뀌어 건수가 어긋나면 결과를 쓰지 않고 중단한다.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

WEEKDAYS = "월화수목금토일"
REVIEW_STEPS = (1, 7, 21)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


# 모양만 다른 가운뎃점과 물결표는 하나로 읽는다(법령·기출 원문마다 다르다). 볼트 원본은 그대로 둔다
SAME = str.maketrans("\u318d\u119e\u2027\uff5e\u301c\u223c", "···~~~")


def need(ok: object, msg: str) -> None:
    if not ok:
        sys.exit(f"중단: {msg}")


KINDS = {".json": "application/json; charset=utf-8", ".html": "text/html; charset=utf-8"}


def upload(out: Path, env: Path | None) -> None:
    """study.json 과 요약서·문서를 비공개 버킷에 덮어쓴다. study.json 은 마지막에 올려 목록이 파일보다 앞서지 않게 한다."""
    text = env.expanduser().read_text(encoding="utf-8") if env else ""

    def cred(k: str) -> str:
        m = re.search(rf"^{k}=(.+)$", text, re.M)
        return os.environ.get(k) or (m[1].strip().strip("\"'") if m else "")

    base, key = cred("SUPABASE_URL").rstrip("/"), cred("SUPABASE_SERVICE_KEY")
    need(base.startswith("https://") and key, "SUPABASE_URL · SUPABASE_SERVICE_KEY 필요(--env)")
    files = [*sorted((out / "sum").glob("ep??.html")), *sorted((out / "doc").glob("*.html")),
             out / "find.json", out / "study.json"]
    for f in files:
        req = urllib.request.Request(
            f"{base}/storage/v1/object/eia-study/{f.relative_to(out).as_posix()}", data=f.read_bytes(), method="POST",
            headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": KINDS[f.suffix],
                     "Cache-Control": "no-cache", "x-upsert": "true"})
        with urllib.request.urlopen(req, timeout=60) as r:
            need(r.status == 200, f"업로드 {f.name} ({r.status})")
    print(f"업로드 {len(files)}개")


def plain(s: str) -> str:
    """굵게 표시와 위키 링크를 걷어낸 화면용 글자."""
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m[1].split("/")[-1], s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", s)
    return re.sub(r"\*\*(.+?)\*\*", r"\1", s).strip()


def tables(text: str) -> list[dict]:
    """마크다운 표를 모두 읽는다. 앞에 | 가 하나 더 붙은 행도 받는다."""
    out: list[dict] = []
    cur: list[list[str]] = []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            row = re.sub(r"^\|{2,}", "|", line.strip()).strip("|")
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]  # '\|' 는 칸을 나누지 않는 글자
            cur.append(cells)
        elif cur:
            if len(cur) >= 2 and all(re.fullmatch(r":?-+:?", c) for c in cur[1]):
                out.append({"head": cur[0], "rows": cur[2:]})
            cur = []
    return out


def table(text: str, first: str, second: str | None = None) -> dict:
    for t in tables(text):
        if t["head"][0] == first and (second is None or t["head"][1] == second):
            return t
    sys.exit(f"중단: 표를 찾지 못함 ({first})")


def section(text: str, title: str) -> str:
    m = re.search(rf"^(#+) {re.escape(title)}[^\n]*\n(.*?)(?=^#{{1,3}} |\Z)", text, re.M | re.S)
    need(m, f"절을 찾지 못함 ({title})")
    return m[2]


class Vault:
    def __init__(self, root: Path) -> None:
        self.root = root

    def glob(self, pattern: str) -> list[Path]:
        folder, _, name = pattern.rpartition("/")
        rx = re.compile(nfc(name).replace(".", r"\.").replace("*", ".*") + r"\Z")
        base = self.root / folder
        return sorted((p for p in base.iterdir() if rx.match(nfc(p.name))), key=lambda p: nfc(p.name))

    def one(self, pattern: str) -> Path:
        hits = self.glob(pattern)
        need(hits, f"파일 없음 ({pattern})")
        return hits[-1]          # 날짜·판 번호가 이름 끝에 붙으므로 마지막이 최신

    @staticmethod
    def read(p: Path) -> str:
        return nfc(p.read_text(encoding="utf-8")).translate(SAME)


# ── 계획 ──────────────────────────────────────────────────────────────────

def full_date(mmdd: str, start: date) -> str:
    """'01-04' 처럼 연도가 빠진 날짜에 연도를 채운다(계획 시작일 이후 첫 날짜)."""
    m, d = map(int, mmdd.split("-"))
    y = start.year if (m, d) >= (start.month, start.day) else start.year + 1
    return date(y, m, d).isoformat()


def read_dates(s: str) -> str:
    """화면에 보일 글의 날짜를 탭의 표기로 바꾼다. '02-18·19' → '2/18·19', '2027-08-21' → '2027년 8월 21일'."""
    s = re.sub(r"(?<![\d-])(\d{4})-(\d\d)-(\d\d)(?![\d-])", lambda m: f"{m[1]}년 {int(m[2])}월 {int(m[3])}일", s)
    return re.sub(r"(?<![\d-])(0\d|1[0-2])-([0-3]\d)((?:[·~][0-3]\d)*)(?![\d-])",
                  lambda m: f"{int(m[1])}/{int(m[2])}" + re.sub(r"(?<=[·~])0", "", m[3]), s)


def read_dates_in(rows: list[dict], *keys: str) -> None:
    for r in rows:
        for k in keys:
            if r[k]:
                r[k] = read_dates(r[k]) if isinstance(r[k], str) else [read_dates(x) for x in r[k]]


def expand_dates(token: str, start: date) -> list[str]:
    """'02-18·19' → 두 날짜."""
    head, *rest = token.split("·")
    month = head.split("-")[0]
    return [full_date(head, start)] + [full_date(f"{month}-{r}", start) for r in rest]


def parse_plan(text: str) -> dict:
    m = re.search(r"(\d{4}-\d\d-\d\d)~(\d{4}-\d\d-\d\d)의 평일 (\d+)일, 최대 (\d+)시간", text)
    need(m, "계획 기간")
    start = date.fromisoformat(m[1])
    exam = re.search(r"(제\d+회) 필기 (\d{4}-\d\d-\d\d)", text)
    need(exam, "시험일")

    phases = []
    for no_name, span, hours, body in table(text, "단계", "평일 구간")["rows"]:
        no, name = no_name.split(" ", 1)
        a, b = span.split("~")
        phases.append({
            "no": int(no), "name": name, "from": full_date(a, start), "to": full_date(b, start),
            "hours": int(hours), "body": [plain(x) for x in re.split(r"(?<=[^\d])\. ", body) if x],
        })

    # 모의·점검일은 단계 설명 문장에서 날짜와 함께 나온 것만 뽑는다
    mocks: dict[str, dict] = {}
    for p in phases:
        for sent in p["body"]:
            if not re.search(r"모의|점검|단답 1·논술 1|두 교시", sent):
                continue
            law = "법령" in sent and "모의" not in sent
            for tok in re.findall(r"(?<!\d)\d\d-\d\d(?:·\d\d(?!-))*", sent):
                if law:
                    continue
                days = expand_dates(tok, start)
                after = sent.split(tok, 1)[1]
                label = re.split(r"\(|, |、|\d\d-\d\d", after)[0]
                label = re.sub(r"^(에는?|은|는)?\s*", "", label).strip(" .")
                if "3회" in sent:
                    label = "4과목 모의"
                elif label.startswith("4과목 각"):
                    label = "4과목 진단(각 단답 1·논술 1)"
                elif label.startswith("두 교시 연속"):
                    label = "두 교시 연속"
                mocks[days[0]] = {"days": days, "phase": p["no"], "label": label, "goal": None}
    events = [mocks[k] for k in sorted(mocks)]

    goal = re.search(r"중간 점검 목표는 (.+?)이다\.", text)
    need(goal, "목표 점수 문장")
    for part in goal[1].split(", "):
        when = re.match(r"(\d\d-\d\d) (.+)", part)
        if when:
            hit = [e for e in events if full_date(when[1], start) in e["days"]]
            value = when[2]
        elif part.startswith("첫 실전 모의"):
            hit, value = [e for e in events if e["phase"] == 4][:1], part.removeprefix("첫 실전 모의 ")
        else:
            hit = [e for e in events if e["label"].endswith("4과목 모의")][-2:]
            value = part.removeprefix("마지막 두 모의 ")
        need(hit, f"목표 점수의 날짜 ({part})")
        for e in hit:
            e["goal"] = value
    first = re.search(r"과목당 (\d+)점 점검", text)
    if first:
        next(e for e in events if e["phase"] == 1)["goal"] = f"과목 {first[1]}점"

    daily = re.search(r"일반 주에는 매일 (.+?)\.", text)
    need(daily, "하루 배분")
    blocks = [{"name": n, "min": int(v)} for n, v in re.findall(r"([^,]+?) (\d+)분,? ?", daily[1])]
    need(sum(b["min"] for b in blocks) == 240, "하루 배분 합계가 240분이 아님")

    wd = re.search(r"월 (\S+), 화 (\S+), 수 (\S+), 목 (\S+), 금 (.+?)을 기본", text)
    need(wd, "요일별 과목")

    exam_rows = [{"item": plain(r[0]), "when": plain(r[1])} for r in table(text, "항목", "일정(KST)")["rows"]]
    laws = []
    for when, what in table(text, "날짜", "확인")["rows"]:
        for one in when.split(", "):
            week = one.endswith("주")
            day = one.removesuffix(" 주")
            laws.append({"date": day if len(day) == 10 else full_date(day, start), "week": week, "what": plain(what)})
    audio = [{"date": d, "ep": e} for d, e in table(text, "날짜", "편")["rows"]]
    notes = [plain(x[2:]) for x in section(text, "시험 일정").splitlines() if x.startswith("- ")]
    lowest = "점수가 가장 낮은 과목"
    weekdays = [re.sub(r"진단 최저 과목", lowest, d) for d in wd.groups()]
    for r in exam_rows:
        r["when"] = r["when"].replace(f"{exam[2][:4]}-", "")   # 연도는 시험일 제목에 있다
    read_dates_in(exam_rows, "when")
    read_dates_in(phases, "body")
    read_dates_in(laws, "what")
    for x in laws:
        # 편 번호는 작업할 때 쓰는 이름이라 화면에서는 문항으로 읽는다
        x["what"] = re.sub(r"ep\d\d 제(\d+)문", r"100선 \1번", re.sub(r"\bep0?(\d+)는", r"100선 제\1편은", x["what"]))
    url = re.search(r"\]\((https://www\.keiti\.re\.kr/[^)]+)\)", text)

    return {
        "exam": {"round": exam[1], "date": exam[2], "rows": exam_rows, "notes": [read_dates(x) for x in notes], "url": url and url[1]},
        "span": {"from": m[1], "to": m[2], "days": int(m[3]), "hours": int(m[4])},
        "phases": phases, "events": events, "laws": laws, "audio": audio,
        "daily": blocks, "weekdays": weekdays,
    }


def parse_weeks(text: str) -> list[dict]:
    out = []
    for r in table(text, "주차", "기간")["rows"]:
        a, b = r[1].split("~")
        b = b if len(b) == 10 else f"{a[:4]}-{b}"
        phase, plan = re.match(r"(\d)단계 : (.+)", r[2]).groups()
        out.append({
            "no": int(r[0]), "from": a, "to": b, "phase": int(phase), "plan": plain(plan),
            "done": "x" in r[3].lower(), "rate": plain(r[4]),
        })
    read_dates_in(out, "plan", "rate")
    return out


# ── 실행지 ────────────────────────────────────────────────────────────────

def parse_sheet(text: str) -> list[dict]:
    text = re.sub(r"<div style[^>]*></div>", "", text)
    parts = re.split(r"^## (?=\d+일차)", text, flags=re.M)[1:]
    days: dict[int, dict] = {}
    for part in parts:
        head, body = part.split("\n", 1)
        m = re.match(r"(\d+)일차 · (\d{4}-\d\d-\d\d)\((.)\) · (.+)", head)
        need(m, f"실행지 제목 ({head})")
        no, day = int(m[1]), date.fromisoformat(m[2])
        need(WEEKDAYS[day.weekday()] == m[3], f"실행지 요일 ({head})")
        d = days.setdefault(no, {"no": no, "date": m[2]})
        d.update(sheet_front(body, m[4]) if "앞면" in m[4] else sheet_back(body))
    out = [days[k] for k in sorted(days)]
    for d in out:
        need({"steps", "questions", "rubrics", "checks", "line"} <= d.keys(), f"실행지 {d['no']}일차 항목 누락")
        need({q["code"] for q in d["questions"]} == {r["code"] for r in d["rubrics"]}, f"{d['no']}일차 채점표 짝")
    return out


def sheet_front(body: str, title: str) -> dict:
    t = table(body, "예열")
    steps = [{"name": n, "min": int(v.rstrip("분"))} for n, v in zip(t["head"], t["rows"][0])]
    need(sum(s["min"] for s in steps) == 60, "실행지 시간 합계가 60분이 아님")
    warm = re.search(r"\*\*예열 3분\*\* — (.+)", body)
    talk = re.search(r"\*\*말하기 10분\*\* — (.+)", body)
    need(warm and talk, "예열·말하기")
    quote = re.search(r"^> (.+)", body, re.M)
    qs = []
    # 1~4일차: 제목 줄 다음 문단 / 5일차: 한 줄에 제목과 문제
    for m in re.finditer(r"\*\*(\S-[단논]) · \S+ (\d+)분 · (\d+)점 · (모의)\*\*\n\n(.+)", body):
        qs.append({"code": m[1], "min": int(m[2]), "points": int(m[3]), "tag": m[4], "text": plain(m[5])})
    for m in re.finditer(r"\*\*(\S-[단논])\((\d+)점 · (모의)\)\*\* (.+)", body):
        qs.append({"code": m[1], "min": 8 if m[1].endswith("단") else 22, "points": int(m[2]), "tag": m[3], "text": plain(m[4])})
    need(qs, "실행지 문제")
    pick = re.search(r"고르는 순서[^\n]*\n((?:\d\. .+\n)+)", body)
    return {
        "subject": title.split(" — ")[0].replace("최저 점수 과목", "점수가 가장 낮은 과목"), "steps": steps, "warm": plain(warm[1]), "talk": plain(talk[1]),
        "quote": plain(quote[1]) if quote else None, "questions": qs,
        "pick": [plain(x[3:]) for x in pick[1].splitlines()] if pick else [],
    }


def sheet_back(body: str) -> dict:
    rubrics = []
    chunks = re.split(r"^\*\*(?=\S-[단논] 채점\()", body, flags=re.M)[1:]
    for c in chunks:
        head = c.split("\n", 1)[0]
        basis = re.search(r"근거 (.+)", head)
        rows = [{"points": int(r[0]), "what": plain(r[1])} for r in table(c, "배점")["rows"]]
        rubrics.append({"code": head[:3], "basis": basis and plain(basis[1]), "rows": rows})
        total = sum(r["points"] for r in rows)
        need(total == (9 if head[2] == "단" else 25), f"채점표 합계 ({head[:3]} {total})")
    ref = next((t for t in tables(body) if t["head"][:2] == ["절차", "기한·요건"]), None)
    checks = [dict(zip(("when", "code", "first", "heads", "basis"), map(plain, r))) for r in table(body, "구분", "문제")["rows"]]
    line = re.search(r"```text\n(.+?)\n```", body, re.S)
    need(line, "봇 문안")
    return {"rubrics": rubrics, "refs": ref and ref["rows"], "checks": checks, "line": line[1]}


def parse_scoring(text: str) -> list[dict]:
    """답안작성기준의 틀마다 있는 '채점 체크' — 채점표가 없는 날(240분판·모의)의 채점에 쓴다."""
    out = []
    for name, head, mock in (("단답", "틀 A. 단답 9점형", "25점(9+8+8)"), ("논술", "틀 C. 논술 25점형", "75점(25×3)")):
        m = re.search(rf"^### {re.escape(head)}.*?^\| 채점 체크 \| (.+?) \|$", text, re.M | re.S)
        need(m and "\n### " not in m[0], f"채점 체크 ({head})")
        out.append({"name": name, "mock": mock, "checks": [plain(c) for c in m[1].split(" / ")]})
    need("필수 1문제 9점 + 선택 2문제 8점 = 25점" in text and "3문제 × 25점 = 75점" in text, "모의 배점")
    return out


def reviews(sheet: list[dict]) -> list[dict]:
    """실행지 작성 예정일에서 1·7·21일 뒤. 토·일에 걸리면 다음 월요일."""
    out = []
    for d in sheet:
        if d["pick"]:
            continue             # 골라서 다시 쓰는 날은 원래 문제의 간격을 따른다
        for step in REVIEW_STEPS:
            due = date.fromisoformat(d["date"]) + timedelta(days=step)
            due += timedelta(days={5: 2, 6: 1}.get(due.weekday(), 0))
            out.append({"due": due.isoformat(), "step": step, "from": d["date"], "subject": d["subject"],
                        "codes": [q["code"] for q in d["questions"]]})
    return sorted(out, key=lambda r: (r["due"], r["from"]))


# ── 자료 ──────────────────────────────────────────────────────────────────

def parse_items(text: str) -> tuple[dict[int, dict], dict[int, str]]:
    items, eps, ep = {}, {}, 0
    for line in text.splitlines():
        h = re.match(r"## 제(\d+)편 (.+?)(?:\s+〔.*)?$", line)
        if h:
            ep = int(h[1])
            eps[ep] = re.sub(r"^\([^)]*\)\s*|^S 집중편 — ", "", h[2])
        m = re.match(r"(\d+)\. \*\*(.+?)\*\*", line)
        if m and ep:
            items[int(m[1])] = {"no": int(m[1]), "title": m[2], "ep": ep}
    need(sorted(items) == list(range(1, 101)), "100선 번호")
    return items, eps


def ranges(s: str) -> list[int]:
    out: list[int] = []
    for tok in re.findall(r"\d+(?:~\d+)?", s):
        a, _, b = tok.partition("~")
        out += range(int(a), int(b or a) + 1)
    return out


def read_see(see: str, extra: dict[int, str]) -> str:
    """지도의 '볼 자료' 약칭을 읽는 이름으로 바꾼다. '보강5 §3·5' → 분야 이름, '보강B' → 보강 법령."""
    see = re.sub(r"보강5 §([\d·~]+)", lambda m: "보강 분야 " + ", ".join(extra[n] for n in ranges(m[1])), see)
    return re.sub(r",? ?보강([A-Z]\d?(?:·[A-Z]\d?)*)", lambda m: (" · " if m.start() else "") + "보강 법령" + (f" {m[1].count('·') + 1}건" if "·" in m[1] else ""), see)


def parse_map(text: str) -> dict:
    title = re.search(r"^# (.+) 과목 지도", text, re.M)
    head = re.search(r"^> (\d)교시 (\S+) · 중심 주제(?:\(제안\))? : \*\*(.+?)\*\*", text, re.M)
    first = re.search(r"^\*\*말하기 첫 문장(?:\(제안\))?\*\* : (.+)", text, re.M)
    need(title and head and first, "과목 지도 머리")
    rows, scope = [], ""
    for r in table(text, "시험범위")["rows"]:
        scope = scope if r[0] == "〃" else plain(r[0])
        see = plain(r[2])
        nums = re.search(r"100선 ([\d~·\s/]+)", see)
        card = re.search(r"카드 ([\d~·]+)", see)
        rows.append({
            "scope": scope, "topic": plain(r[1]), "see": "" if see == "공백" else see,
            "items": ranges(nums[1]) if nums else [], "cards": ranges(card[1]) if card else [],
            "extra": parse_refs(see)["extra"], "laws": parse_refs(see)["laws"],
            "gap": "" if r[3] == "–" else plain(r[3]), "blank": see == "공백",
        })
    return {"subject": title[1], "period": int(head[1]), "time": head[2], "center": head[3], "first": plain(first[1]), "rows": rows,
            "figure": parse_figure(text)}


def parse_figure(text: str) -> dict:
    """지도 그림(mermaid) → 왼쪽 칸 · 가운데 · 오른쪽 칸. 칸 이름(subgraph)이 있으면 그 안은 순서가 있는 단계다."""
    src = re.search(r"```mermaid\n(.+?)\n```", text, re.S)
    need(src, "과목 지도 그림")
    sides: dict[str, list[list[str]]] = {"a": [], "b": [], "c": []}
    for label, side in re.findall(r'\w+(?:\[|\(\[)"(.+?)"(?:\]\)|\]):::([abc])', src[1]):
        sides[side].append([x.strip() for x in label.split("<br/>")])
    need(len(sides["c"]) == 1 and len(sides["a"]) >= 2 and len(sides["b"]) >= 2, "과목 지도 그림의 칸")
    titles = re.findall(r'subgraph \w+\["(.+?)"\]', src[1])
    need(len(titles) in (0, 2), "과목 지도 그림의 묶음")
    before, after = titles or (None, None)
    return {"before": {"title": before, "nodes": sides["a"]}, "center": sides["c"][0], "after": {"title": after, "nodes": sides["b"]}}


def drive_url(p: Path) -> str:
    """구글 드라이브 데스크톱이 파일에 달아 둔 ID → 드라이브 주소. 공유 설정은 바꾸지 않으므로 본인 계정으로만 열린다."""
    r = subprocess.run(["xattr", "-p", "com.google.drivefs.item-id#S", str(p)], capture_output=True, text=True)
    need(re.fullmatch(r"[\w-]{20,}", r.stdout.strip()), f"드라이브 파일 ID({p.name})")
    return f"https://drive.google.com/file/d/{r.stdout.strip()}/view"


def parse_chapters(text: str, items: list[int]) -> dict[int, str]:
    """음원 구간표('04:00  2. …') → 문항 번호별 시작 시각. 구간 순서는 그 편의 문항 순서와 같다."""
    at = [(int(m), s) for m, s in re.findall(r"^(\d+):(\d\d)  \d+\. ", text, re.M)]
    need(len(at) == len(items) and at == sorted(at), "음원 구간표")
    return {n: f"{m}:{s}" for n, (m, s) in zip(items, at)}


def script_text(text: str, items: list[dict], at: dict[int, str]) -> str:
    """대본의 '○ 번째 문제입니다' 앞에 문항 제목과 음원 시작 시각을 넣어 목차와 위치를 만든다."""
    rest = iter(items)
    out = []
    for line in text.splitlines():
        if re.match(r"진행자: .{0,16}번째 문제", line):
            i = next(rest, None)
            need(i, "대본의 문항 수")
            out += [f"## {i['no']}. {i['title']}" + (f" ({at[i['no']]})" if at else ""), ""]
        out.append(re.sub(r"^(진행자|해설자): ", r"**\1** ", line))
    need(next(rest, None) is None, "대본의 문항 수")
    return "\n".join(out)


# ── 시작 기준 ─────────────────────────────────────────────────────────────

def parse_refs(s: str) -> dict:
    """'100선 5·98 · 카드 3 · 보강5 §1·2' → 번호 목록."""
    def pick(label: str) -> list[int]:
        m = re.search(label + r"(\d+(?:[~·]\d+)*)", s)
        return ranges(m[1]) if m else []
    law = re.search(r"보강([A-Z]\d?(?:·[A-Z]\d?)*)", s)
    return {"items": pick("100선 "), "cards": pick("카드 "), "extra": pick("보강5 §"), "laws": law[1].split("·") if law else []}


def parse_start(text: str) -> dict:
    prep = [{"what": plain(r[1]), "todo": plain(r[2]), "min": plain(r[3]), **parse_refs(r[1])}
            for r in table(text, "순서", "볼 자료")["rows"]]
    days = [{"date": r[0], "subject": plain(r[1]).replace("최저 과목", "점수가 가장 낮은 과목"), **parse_refs(r[2])} for r in table(text, "날짜", "과목")["rows"]]
    need(prep and days, "시작 기준 표")
    for d in days:
        need(date.fromisoformat(d["date"]).weekday() < 5, f"시작 기준의 주말 날짜 ({d['date']})")
        need(d["items"] or d["cards"] or d["extra"], f"시작 기준의 자료 ({d['date']})")
    need([d["date"] for d in days] == sorted({d["date"] for d in days}), "시작 기준의 날짜 순서·중복")
    return {"prep": prep, "days": days}


# ── 문서: 노트를 브라우저에서 바로 읽는 HTML 로 ─────────────────────────────

# 화면 사본의 색 이름표. 표준 문서(DOC_CSS)와 인쇄용 원본(요약서·실행지)의 사본이 함께 쓴다.
# 이름: (화면에 쓸 색, 원본에서 이 색으로 모을 값들)
PALETTE = {
    "ink": ("#222", "#222 #333 #1f2a25"), "muted": ("#56615a", "#56615a #444 #555 #5f5f5f #666 #6b6b6b #777 #888 #999"),
    "page": ("#fff", "#fff #ffffff"), "brand": ("#174332", "#174332"), "label": ("#4a6b5b", "#4a6b5b"), "on-brand": ("#d6e6dc", "#d6e6dc #cfe0d5"),
    "soft": ("#eef2ef", "#eef2ef"), "soft2": ("#f4f8f5", "#f4f8f5 #f4f6f4 #f6f6f6 #f7f7f7"), "tint": ("#e3eee7", "#e3eee7 #e8f0eb"), "hover": ("#dfe9e3", "#dfe9e3"),
    "line": ("#d5dcd7", "#d5dcd7 #e3e3e3"), "card-line": ("#c7dbcf", "#c7dbcf #cbd6cf #d3e2d8 #bcd3c4"), "edge": ("#9fc0ad", "#9fc0ad #9fb5a8"), "mid": ("#5f8f74", "#5f8f74"),
    "off": ("#9a9a9a", "#9a9a9a #aaa #bbb #ccc"), "off-soft": ("#eee", "#eee"),
    # 제도 색: 전략 파랑 · 환평 보라 · 소규모 황토
    "sea": ("#2b5c8a", "#2b5c8a"), "sea-edge": ("#9db6d1", "#9db6d1"), "sea-soft": ("#f2f6fb", "#f2f6fb #e6eef7"),
    "eia": ("#6b4c9a", "#6b4c9a"), "eia-edge": ("#b8a5d0", "#b8a5d0 #d8cde8"), "eia-soft": ("#f6f2fa", "#f6f2fa #efe9f6"),
    "small": ("#93650c", "#93650c"), "small-edge": ("#d2b77e", "#d2b77e #e2cc9c"), "small-soft": ("#fbf6ea", "#fbf6ea #f7efdc"),
    # 차이 키워드와 문제점
    "key": ("#b5481a", "#b5481a #c0501f"), "on-brand-key": ("#ffb38a", "#ffb38a"),
    "warn": ("#7a3e00", "#7a3e00 #5a3000"), "warn-edge": ("#b9875a", "#b9875a"), "warn-soft": ("#fbf4ec", "#fbf4ec"),
}
COLOR = {old: f"var(--{name})" for name, (_, olds) in PALETTE.items() for old in olds.split()}
ROOT = ":root{" + ";".join(f"--{name}:{value}" for name, (value, _) in PALETTE.items()) + "}"

DOC_CSS = ROOT + """
*{box-sizing:border-box}html{background:var(--soft);scroll-behavior:auto}
body{max-width:860px;margin:24px auto;padding:28px 34px;background:var(--page);box-shadow:0 1px 6px rgba(0,0,0,.12);color:var(--ink);
font:.9375rem/1.65 Pretendard,-apple-system,BlinkMacSystemFont,system-ui,Roboto,sans-serif;word-break:keep-all;overflow-wrap:anywhere}
h1{color:var(--brand);font-size:1.5rem;line-height:1.35;margin:0 0 12px}
h2{background:var(--brand);color:var(--page);font-size:1.125rem;line-height:1.45;margin:28px 0 10px;padding:7px 14px;scroll-margin-top:8px}
h3{color:var(--brand);font-size:1.125rem;line-height:1.45;margin:24px 0 8px}h4,h5{color:var(--brand);font-size:1rem;line-height:1.5;margin:18px 0 6px}h5{font-size:.9375rem}b{color:var(--brand)}mark{background:none;color:inherit;font-weight:700;text-decoration:underline;text-underline-offset:3px}a{color:var(--brand)}
ul,ol{margin:4px 0 8px;padding-left:22px}li{margin:3px 0}li ul,li ol{margin:2px 0 6px}
ol:has(>li.n),ul:has(>li.n){display:grid;grid-template-columns:max-content minmax(0,1fr);column-gap:.45em;padding-left:4px}
:has(>li.n)>li:not(.n){grid-column:1/-1;margin-left:18px}li.n{display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:baseline}
li.w{list-style:none;text-indent:-1.3em}:has(>li.n)>li.w:not(.n){margin-left:0;padding-left:1.3em}li.w>ul,li.w>ol,li.w a.r{text-indent:0}
h4.o{display:flex;column-gap:.3em;margin:18px 0 6px;font-size:1.0625rem;line-height:1.5;color:var(--brand)}h4.o span{flex:none;min-width:1.5em}div.o{margin-left:22px}
:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n,div.o>ol>li.n{margin-top:8px}
li.n>div>:is(ol,ul):has(>li.n){padding-left:0}li.n>div>:is(ol,ul):first-child{margin-top:0}li.n>div>:is(ol,ul):first-child>li:first-child{margin-top:0}
.kw{margin-top:2px}.kw>span{display:inline-block;max-width:100%;margin-right:.25em}
:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n>.d,:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n>div>.h,div.o>ol>li.n>.d,div.o>ol>li.n>div>.h{font-size:1rem;font-weight:700}
blockquote{margin:8px 0;padding:8px 14px;background:var(--soft);border-left:4px solid var(--brand)}
.t{overflow-x:auto;margin:6px 0 12px}table{width:100%;border-collapse:collapse;font-size:.875rem}
th,td{border:1px solid var(--line);padding:6px 9px;vertical-align:baseline;text-align:left;overflow-wrap:break-word}.k{white-space:nowrap}th{background:var(--soft2);color:var(--brand)}
code{background:var(--soft);padding:1px 4px}pre{background:var(--soft);padding:10px 14px;overflow-x:auto}hr{border:0;border-top:1px solid var(--line);margin:20px 0}
.src{color:var(--muted);font-size:.75rem}.src a.r{display:inline-block;max-width:100%;min-width:0;padding:0;margin:0;text-align:left;font-weight:400;color:inherit;text-decoration-color:var(--edge)}.src a.r:is(:hover,:focus-visible){color:var(--brand)}
details{margin:14px 0 18px}details>summary{padding:11px 14px;border:1px solid var(--card-line);border-radius:8px;cursor:pointer;font-weight:700;color:var(--brand)}summary:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
:is(.t,pre):focus-visible{outline:2px solid var(--brand);outline-offset:2px}
.ask{margin:12px 0 14px;padding:11px 15px;border:1px solid var(--edge);border-radius:8px;background:var(--soft)}.ask b{display:block;font-size:.75rem}.ask p{margin:2px 0 0;font-weight:600}.ask .src{font-weight:400}
nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:14px 0 18px}
nav a{display:block;padding:11px 13px;border:1px solid var(--card-line);border-radius:8px;background:var(--page);text-decoration:none;font-size:.875rem;line-height:1.5;color:var(--ink);break-inside:avoid}
nav a:hover{background:var(--soft);border-color:var(--brand)}nav a:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
nav i{display:block;font-style:normal;font-size:.75rem;font-weight:700;color:var(--label)}nav b{display:block}nav small{display:block;margin-top:3px;font-size:.75rem;color:var(--muted)}
a.r{display:inline-block;padding:2px 5px;margin-inline:-5px;border-radius:4px;font-weight:600;text-underline-offset:3px}a.r:hover,a.r:focus-visible{background:var(--hover)}
li.n>div>a.r:first-child{display:inline;margin-left:-5px}
@media(max-width:640px),(pointer:coarse){a.r{min-width:44px;padding:11px 7px;margin:-8px -7px;text-align:center}td a.r:not(:only-child){margin-inline:0}li.n>div>a.r:first-child{margin-left:-7px}td>a.r,li.n>div>a.r:first-child,a.solo{display:inline-flex;align-items:center;justify-content:center;min-height:44px;min-width:44px}li.n>div>a.r:first-child,a.solo{justify-content:flex-start}li.n:has(>div>a.r:first-child){align-items:baseline}.src.end{display:block;margin:-8px 0 -4px}.src a.r{display:inline-block;padding:3px 4px;margin:0 -2px}.src.end a.r{padding-block:13px}}
.rs a.r{padding-inline:3px;margin:0}blockquote+.t{margin-top:16px}
@media(max-width:640px),(pointer:coarse){a.r.d1{margin-inline:-17px}a.r.d2{margin-inline:-12px}td a.solo,.rs a.r{margin-block:0}td a.r,.rs a.r{margin-inline:0}.rs{margin-inline:-12px}.rs a.r{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px}}
@media screen{@supports(overflow-anchor:auto){.part{display:flow-root;content-visibility:auto;contain-intrinsic-size:auto calc(var(--n)*.63px);margin-inline:-12px;padding-inline:12px}@media(max-width:640px){.part{contain-intrinsic-size:auto calc(var(--n)*1.2px)}}}}
@media(max-width:640px){table.st{display:grid;grid-template-columns:auto auto minmax(0,1fr);min-width:0!important;border:1px solid var(--line)}.st :is(thead,tbody,tr){display:grid;grid-column:1/-1;grid-template-columns:subgrid}.st :is(th,td){border:0}.st :is(th,td):last-child{grid-column:1/-1;padding-top:0}.st tbody tr{border-top:1px solid var(--line)}.st td:not(:last-child){color:var(--brand);font-weight:600}}
@media(max-width:640px){div.o{margin-left:10px}body{margin:0;padding:18px 16px}nav{grid-template-columns:repeat(auto-fit,minmax(min(100%,8rem),1fr));gap:8px}nav a{padding:11px}}
@page{size:A4;margin:12mm}
@media print{#toc,#articles{display:none}html{background:var(--page)}body{margin:0;padding:0;box-shadow:none;max-width:none}h1,h2,h3,h4,h5{break-after:avoid}blockquote,tr,.ask{break-inside:avoid}}
"""


# 200주제 카드는 A4 한 쪽으로 인쇄한다 — 두 단, 작은 글자. 화면에는 영향이 없다
TOPIC_CSS = """<style>@page{size:A4;margin:8mm}
@media print{html{font-size:10px!important}body{font-size:8.3pt!important;line-height:1.36!important}main{columns:2;column-gap:5mm}h1{column-span:all;font-size:12pt!important;margin:0 0 1.5mm!important;padding:0!important}
h2{font-size:9.4pt!important;margin:1.6mm 0 .8mm!important;padding:.5mm 2mm!important}h3{font-size:8.8pt!important;margin:1mm 0 .3mm!important}:is(ul,ol,p){margin:.2mm 0!important}li{margin:0!important}:is(th,td){padding:.4mm 1mm!important;font-size:7.6pt!important;line-height:1.25!important}
:is(ol,ul):has(>li.n){display:block!important;padding-left:1.7em!important}li.n{display:block!important}li.n>span:first-child{float:left;margin-left:-1.7em}li:not(:has(li)),tr{break-inside:avoid}:is(h2,h3),li.n>div>.h{break-after:avoid}
.t{margin:.6mm 0!important;overflow:visible!important}table{min-width:0!important;width:100%}a.r{color:inherit!important;text-decoration:none!important}}
/* 도식 */
.fg{margin:6px 0 14px;padding:0;list-style:none;print-color-adjust:exact;-webkit-print-color-adjust:exact}.fg :is(ul,ol){margin:0;padding:0;list-style:none}.fg li{margin:0}:is(.ct,.rw,.nm)>li>b,.nm span,.bd>b{display:block}.fg small{display:block;font-size:.8125rem;color:var(--muted);font-weight:400}.fg em{font-style:normal;font-weight:700;color:var(--brand)}
.ct,.nm,.cp{display:flex;flex-wrap:wrap;gap:8px}.ct>li{flex:1 1 13.5rem;min-width:0;padding:9px 12px;border:1px solid var(--card-line);border-radius:8px}.ct>li.wide{flex-basis:100%}.ct p{margin:5px 0 0;padding-top:5px;border-top:1px solid var(--line)}
.cp>li{flex:1 1 auto;max-width:100%;padding:6px 11px;border-radius:6px;background:var(--soft)}.cp>li.wide{flex-basis:100%;padding:0;background:none}.cp .fl{margin:0}.cp i{margin-right:7px;font-style:normal;font-weight:700;color:var(--label)}
.rw>li{display:grid;grid-template-columns:9.5rem minmax(0,1fr);gap:12px;padding:7px 2px;border-bottom:1px solid var(--line)}.rw>li:first-child{border-top:1px solid var(--line)}
.nm>li{flex:1 1 11rem;padding:9px 12px;border-radius:8px;background:var(--tint)}.nm b{font-size:1rem;line-height:1.45}.nm span{font-size:.8125rem;color:var(--muted)}
.fl{display:flex;flex-wrap:wrap;gap:8px 22px}.fl>li{position:relative;min-width:min-content;overflow-wrap:break-word;flex:1 1 7.5rem;padding:9px 11px;border:1px solid var(--edge);border-radius:8px;background:var(--soft2);text-align:center}.fl>li:not(:last-child)::after{content:"→";position:absolute;left:100%;top:50%;width:22px;transform:translateY(-50%);text-align:center;font-weight:700;color:var(--mid)}.fl.long{padding-right:22px}.ct .fl{margin-top:5px}.ct .fl>li{padding:5px 8px}
.bd{padding:10px 12px;border:1px solid var(--card-line);border-radius:8px}.bd>b{margin-bottom:6px}.bd li{display:grid;grid-template-columns:9.5rem minmax(0,1fr) 11rem;gap:10px;align-items:center;padding:3px 0}.bd u{position:relative;display:block;height:14px;background:var(--soft);text-decoration:none}.bd u>i{position:absolute;inset-block:0;background:var(--mid)}.bd u>i+i{background:var(--edge)}.bd li>em{line-height:1.4}.bd .ax{font-size:.75rem;color:var(--muted)}.bd .ax u{display:flex;justify-content:space-between;height:auto;background:none}
.pi{display:grid;grid-template-columns:minmax(0,1fr) 22px minmax(0,1fr);gap:8px 6px}.pi h3{margin:12px 0 0}.pi>div{padding:9px 12px;border:1px solid var(--edge);border-radius:8px;background:var(--soft2)}.pi>div.q{border-color:var(--warn-edge);background:var(--warn-soft)}.pi>i{align-self:center;text-align:center;font-style:normal;font-weight:700;color:var(--mid)}.pi li+li{margin-top:6px;padding-top:6px;border-top:1px solid var(--line)}.pi li li,.pi li li+li{margin:3px 0 0;padding:0;border:0}.pi .no{display:inline;margin-right:5px}
@media screen and (max-width:640px){.rw>li{grid-template-columns:1fr;gap:1px}.fl,.fl.long{flex-direction:column;gap:20px;padding-right:0}.fl>li{flex:none}.fl>li:not(:last-child)::after{content:"↓";left:0;width:100%;top:100%;transform:none;line-height:20px}.bd li{grid-template-columns:1fr auto;gap:2px 10px}.bd u{grid-area:2/1/3/3}.bd .ax span{display:none}.bd .ax u{grid-area:1/1/2/3}.pi,.pi.deep{grid-template-columns:1fr 1fr}.pi>:is(div,i){grid-column:1/-1}.pi>h3+i{display:none}.pi>i{transform:rotate(90deg)}.pi.two{display:flex;flex-direction:column}.pi.two>h3+i+h3{order:1}.pi.two>div:last-child{order:2}}
@media print{.fg{margin-right:.3mm!important;margin-block:.5mm 1mm!important;break-before:avoid}.fg>li{break-inside:avoid}.fg small,.nm span,.bd .ax{font-size:7pt!important}.ct,.nm,.cp{gap:.7mm}.ct>li{flex-basis:36mm;padding:.5mm 1.3mm;border-radius:1mm}.ct p{margin:.3mm 0 0!important;padding-top:.3mm}.cp>li{padding:.3mm 1.3mm;border-radius:1mm}.cp i{margin-right:1mm}.rw>li{grid-template-columns:22mm minmax(0,1fr);gap:1.5mm;padding:.4mm 0}.nm>li{flex-basis:28mm;padding:.5mm 1.3mm;border-radius:1mm}.nm b{font-size:8pt!important;line-height:1.3}.fl{gap:.8mm 3.4mm}.fl.long{padding-right:3.4mm}.fl>li,.ct .fl>li{flex-basis:12mm;padding:.4mm .8mm;border-radius:1mm}.fl>li:not(:last-child)::after{width:3.4mm}.bd{padding:.7mm 1.3mm;border-radius:1mm;break-inside:avoid}.bd>b{margin-bottom:.3mm}.bd li{grid-template-columns:22mm minmax(0,1fr) 28mm;gap:1.5mm;padding:.2mm 0}.bd u{height:2mm}.pi{grid-template-columns:minmax(0,1fr) 3mm minmax(0,1fr);gap:.8mm .5mm}.pi.deep{grid-template-columns:minmax(0,2fr) 3mm minmax(0,3fr)}.pi h3{break-after:avoid}.pi>div{break-inside:avoid;padding:.6mm 1.3mm;border-radius:1mm}.pi li+li{margin-top:.4mm!important;padding-top:.4mm}.pi li li,.pi li li+li{margin:.2mm 0 0!important;padding:0}}
</style>"""
# 200주제 카드의 파일 번호 — 기출 주제는 001~170, 최신 주제는 N01~N30
TOPIC = r"(\d{3}|N\d\d)"


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w\]])\[([ x])\](?![(\[])", lambda m: f'<span role="img" aria-label="{"완료" if m[1] == "x" else "아직"}">{"☑" if m[1] == "x" else "☐"}</span>', s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s.replace("==노란 강조==", "==밑줄 강조=="))  # 화면의 강조는 밑줄(DOC_CSS)
    s = re.sub(rf"\[\[(?:[^\]|]*/)?{TOPIC}_[^\]|]+\|([^\]]+)\]\]", lambda m: link(f"open=doc/topic{m[1]}", m[2]), s)
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m[1].split("/")[-1], s)
    s = re.sub(r"\[([^\]]+)\]\((https?://(?:[^()\s\"]|\([^()\s\"]*\))+)\)", r'<a class="r" href="\2" target="_blank" rel="noopener">\1</a>', s)
    # 답안 뼈대 카드의 근거 표시([법 L12]) 는 옅게
    return re.sub(r"(\[(?:법|령|규|별|규별) L[^\]]+\])", r'<span class="src">\1</span>', s)


# 항목 글이 스스로 번호로 시작하는 경우. 날짜(2026. 9. 1.)와 수치(25점 …)는 뺀다
NUMBERED = re.compile(
    r"\**(?:[①-⑳㉑-㉟⑴-⒇]"  # ①
    r"|(?:\((?:\d{1,2}|[가-하])\)|\d{1,2}(?:-[가-하\d])?[.)]|[가-하][.)]|[A-Z][.)])\s+(?!\d+\.)"  # 1. 1) (1) 2-가) 가. A.
    r"|(?:제\d+[조항호](?:의\d+)?|\d{1,3}(?:의\d+)?호(?:의\d+)?|[가나다라마바사아자차카타파하]목)(?:제\d+[항호](?:의\d+)?|[·~]?[가나다라마바사아자차카타파하]목)*(?=[\s(]|$))"  # 제9조제1항 · 1호 · 가목
)


# 그중 번호를 따로 한 칸에 두고 글을 내어쓰는 것. 조문(제9조제1항 …)은 번호가 아니라 글의 일부라서 뺀다
MARKER = re.compile(r"(\**)((?:[①-⑳㉑-㉟⑴-⒇]'?|\((?:\d{1,2}|[가-하])\)|\d{1,3}(?:-[가-하\d])?[.)]|[가-하A-Z][.)]|제?\d{1,3}(?:의\d+)?호(?:의\d+)?(?=\s)|[가-하]목(?=\s)))(?:\s+:(?=\s))?\s*(.+)")


# 개요 번호: 'Ⅰ. 제목' 은 아래 내용을 한 단계 들이고, '1. 제목 : …' 은 제목까지만 굵게 한다(굵기는 하위 항목이 있는 목록에만, DOC_CSS)
ROMAN = re.compile(r"([Ⅰ-Ⅻ]\.) (.+)")
HEAD = re.compile(r"([^*`\[:→]{1,30}?)((?: :| →)(?: .*)?)")


# 한 항목 안에 이어 쓴 번호(① … ② …, 가. … 나. …, 1) … 2) …)는 아래 단계 목록으로 나눈다. 번호가 첫 번호부터 차례로 이어질 때만
RUNS = [list("①②③④⑤⑥⑦⑧⑨⑩"), [f"{c}." for c in "가나다라마바사아자차카타파하"], [f"{c})" for c in "가나다라마바사아자차카타파하"], [f"{n})" for n in range(1, 15)]]


def split_run(item: str) -> tuple[str, list[tuple[str, str]]]:
    """'머리 : ① 가 ② 나' → ('머리 :', [('①', '가'), ('②', '나')]). 나눌 것이 없으면 (item, [])."""
    for marks in RUNS:
        m = re.search(rf"(?<= [:→=]) {re.escape(marks[0])} ?(?=\S)", item)
        if not m:
            continue
        parts, at, pos = [], m.end(), m.end()
        for k, mark in enumerate(marks[1:], 1):
            n = re.search(rf"(?:,| /)? {re.escape(mark)} ?(?=\S)", item[pos:])
            parts.append((marks[k - 1], item[at:pos + n.start()] if n else item[at:]))
            if not n:
                break
            at = pos = pos + n.end()
        if len(parts) > 1 and all(len(t) > 3 and not re.match(r"(?:및|또는|과|와|외|부터) ", t) for _, t in parts):
            return item[:m.start()], parts
    return item, []


# '암기 키워드 : 가 / 나 / 다' 는 콜론 다음 줄부터, 낱말 묶음이 중간에서 끊기지 않게 둔다
KEYWORDS = re.compile(r"((?:암기 )?키워드) : (.+)")


def keywords(text: str) -> str:
    cut, tail = (" / ", " /") if " / " in text else (", ", ",")
    words = text.split(cut)
    return '<div class="kw">' + " ".join(f"<span>{inline(w)}{tail if k < len(words) else ''}</span>" for k, w in enumerate(words, 1)) + "</div>"


def group_sub(page: str) -> str:
    """잇달아 나온 '2-가) … 2-나) …' 를 '2)' 아래 '가) … 나) …' 로 묶어 번호 칸을 맞춘다."""
    one = r'<li class="n"><span>%s-([가-하]\))</span>(<div>(?:(?!<li|</li>).)*</div></li>)'

    def sub(m: re.Match) -> str:
        items = re.sub(one % r"\d+", r'<li class="n"><span>\1</span>\2', m[0], flags=re.S)
        return f'<li class="n"><span>{m[1]})</span><div><ul>{items}</ul></div></li>'
    return re.sub(r'<li class="n"><span>(\d+)-[가-하]\)</span><div>(?:(?!<li|</li>).)*</div></li>(?:<li class="n"><span>\1-[가-하]\)</span><div>(?:(?!<li|</li>).)*</div></li>)+', sub, page, flags=re.S)


NAV = r"((?:카드 )?\d+(?=\.)|제\d+장(?:의\d+)?|\[별표 [\d의]+\])\.? *(.+)"


# 날짜(2000-01-01~01-03)와 고시 번호(제2000-10호)는 붙임표에서, 가운뎃점으로 이은 말은 가운뎃점 앞에서 줄을 바꾸지 않는다
DATE = re.compile(r"(?<![\w/-])(?:(?:\d{4}-)?\d\d-\d\d(?![\w/-])|제\d{4}-\d+호)")
UNIT = re.compile(r"(?<=[\d만천억]) (?=(?:세?제곱)?(?:킬로|센티)?미터|킬로와트|퍼센트|데시벨|톤|[㎡㎥㎞]|(?:k?m[²³]?|ha|dB|[kM]W|ppm)(?![A-Za-z]))")  # 숫자와 단위는 붙여 둔다
DOTS = re.compile(r"(?=[^\s·]*·)[^\s\u2060]{12,}")


def line_breaks(page: str) -> str:
    """본문 글의 줄바꿈 자리를 정한다. 링크를 모두 단 뒤에 부른다."""
    head, body = page.split("<main>", 1)
    out, skip = [], ""
    for part in re.split(r"(<[^>]+>)", body):
        tag = re.match(r"<(/?)(\w+)", part)
        if tag:
            skip = "" if tag[1] and tag[2] == skip else skip or (tag[2] if not tag[1] and tag[2] in ("nav", "pre") else "")
        elif not skip:
            part = UNIT.sub("\u00a0", part.replace(" · ", "\u00a0· "))
            part = DATE.sub(r'<span class="k">\g<0></span>', DOTS.sub(lambda m: re.sub(r"·(?=[^·])", "·<wbr>", m[0]), part))
            part = re.sub(r"(?<=[^\s>])·", "\u2060·", part)
        out.append(part)
    body = "".join(out)
    body = re.sub(r'<a class="r("[^>]*>)(\d{1,2})</a>', lambda m: f'<a class="r d{len(m[2])}{m[1]}{m[2]}</a>', body)     # 폰에서 짧은 번호 둘레가 벌어지지 않게
    body = re.sub(r'\((<span class="rs">)?(<a class="r d\d"[^>]*>\d+</a>)', r'\1<span class="k">(\2</span>', body)   # 여는 괄호는 번호와 붙인다
    return head + "<main>" + body


def columns(head: list[str], rows: list[list[str]]) -> tuple[list[str], str]:
    """표 칸의 표시: 날짜·구분처럼 짧은 칸은 줄을 바꾸지 않고, 칸이 많으면 좁은 화면에서 옆으로 밀어 보게 한다."""
    need(all(len(r) == len(head) for r in rows), f"표 칸 수 ({head[0]})")
    size = [max(len(plain(c)) for c in col) for col in zip(head, *rows)]
    room = 110 if len(head) > 4 else 80
    width = sum(min(n * 14 + 20, 160 if n <= 10 else room) for n in size)
    short = [n <= 10 for n in size]
    short[-1] = size[-1] <= (14 if len(head) > 4 else 10)
    # 본문 너비(792px)를 조금 넘는 표는 본문에 맞춘다. 네 칸 가운데 마지막만 긴 표는 좁은 화면에서 그 칸을 아래에 편다(DOC_CSS 의 .st)
    stack = ' class="st"' if len(head) == 4 and size[-1] > 100 and max(size[:-1]) < 60 else ""
    return [' class="k"' if k else "" for k in short], f'{stack} style="min-width:{width if width > 860 else min(width, 790)}px"'


def nav_card(href: str, label: str) -> str:
    """목차의 박스 카드 하나: 번호(있으면) / 제목 / 끝 괄호나 '—' 뒤의 덧붙임."""
    hit = re.fullmatch(NAV, label)
    no, name = hit.groups() if hit else ("", re.sub(r"\s*〔[^〕]*〕$", "", label))
    name = name.replace("·", "&#8288;·")  # 가운뎃점이 줄 맨 앞에 오지 않게
    m = re.fullmatch(r"(.+?)(?:\(([^()]+)\)| — (.+))", name)
    sub = f"<small>{m[2] or m[3]}</small>" if m else ""
    main = re.sub(r"\([^()]*\)", r'<span style="display:inline-block">\g<0></span>', m[1] if m else name)  # 닫는 괄호가 홀로 내려가지 않게
    return f'<a href="{href}">{f"<i>{no}</i>" if no else ""}<b>{main}</b>{sub}</a>'


# 화면 사본의 글 다듬기: 콜론은 ' : ' 로, 파일 경로·작업 꼬리표는 읽는 이름으로. 볼트 원본은 그대로 둔다
# 영문 뒤의 콜론(SDGs: Sustainable …)은 기출·법령 원문이라 두고, 시각(0:30)과 주소는 뒤가 빈칸이 아니라 걸리지 않는다
COLON = re.compile(r"(?<=[가-힣\d)\]」}%*>])((?:</\w+>)*):(\**(?:</\w+>)*) (?=\S)")
EP = r"(ep\d\d(?:~ep\d\d)?)(?:\.md)?"
LAWCARD = {"A": "협의업무 처리규정 답안카드", "B": "전략환경영향평가 답안카드", "C": "시행령 별표 1·2·3 핵심 카드", "C2": "시행령 별표 4 소규모 환경영향평가 대상 카드"}
READ = [(re.compile(a), b) for a, b in (
    (r"VERIFY 표\(`60-대본/_verify/?`\)", "대본 검증표"), (r"VERIFY 표(?!준)", "검증표"),
    (rf"`?60-대본/_verify/{EP}`?", r"검증표 \1"), (r"`?60-대본/_verify/?`?", "대본 검증표"), (rf"`?60-대본/{EP}`?", r"대본 \1"),
    (r"`?04-ETC/[^`\n]*?/기출문제_평가사`?", "기출문제 폴더"), (r"`?_첨부/eia-100-outline_초안\.md`?", "100선 개요"),
    (r"`?eia-assessor-written-exam-100-(\d{4}-\d\d-\d\d)\.html`?", r"\1판"),
    (r"`?(?:10-개념/)?_old/100선_목차\.md`?", "100선 목차 2026-12-13 보정 전 판"), (r"`?(?:10-개념/)?_old/100선_목차_(\d{4})(\d\d)(\d\d)_기출대조전\.md`?", r"100선 목차 \1-\2-\3 기출 대조 전 판"),
    (r"`?(?:40-법령요약/)?\d\d_[^`\s|\]]*_보강([A-Z]\d?)_\d{8}(?:\.md)?`?", lambda m: LAWCARD[m[1]]),
    (r"(?<!\d)06 협의업무 처리규정 카드|(?<!\d)06 카드(?= \d+항)", "협의업무 처리규정 답안카드"), (r"(?<!\d)07 카드(?= \d+항)", "전략환경영향평가 답안카드"),
    (r"\[백업 (?=\d)", "[이전판 "), (r"`\[백업 n\]`", "`[이전판 n]`"), (r"백업본", "이전판"), (r"백업(?= (?:\d|집계|하천기본계획|빈출표|기재값|실무 빈출))", "이전판"), (r"지시서의 (?=\")", "처음 기준인 "), (r"vault 문서", "노트"),
    (r"Codex 독립 검증", "독립 검증"), (r"이 파일을 학습 일정 정본으로 사용한다", "이 계획이 학습 일정의 기준이다"),
    (r"(?:\[\[(?:30-답안틀/)?)?환평_첫주실행지_60분판_\d{8}(?:\|[^\]\n]*)?(?:\]\])?(?: 60분판 실행지)?", "60분판_첫주실행지"), (r"\(목차 (?=`?(?:\[\[)?(?:10-개념/)?100선_목차)", "("), (r"환평_학습계획_v4_재검토_\d{8}", "학습계획 재검토 기록"),
    (r"(제1~28회_기출_빈도분석)_\d{8}", r"\1"), (r"환평_5개공백_보강·자료재구축계획", "5개 공백 보강·자료 재구축 계획"),
    (r"환평_주간진도관리_운영기준", "주간진도관리 운영기준"), (r"`\d\d-[가-힣]+/([^`/]+)\.md`", r"\1"), (r"(?<![\w/\[])40-법령요약(?![\w/])", "법령 요약"),
    (r" \[수집 완전\]", ""), (r"(?<![\w$\\}])\{([SAB])\}(?!\{)(?:등급)?", r"\1등급"),
    (r"(?m)(?<![가-힣])(정|국|실|제)-([단논]) (?:/|\|(?!.*\|$)) (?=\d+점)", lambda m: f"{SUBJECT[m[1]]}{'단답' if m[2] == '단' else '논술'} · "),
    (r"(?m)^(# )(?:\d\d )?(.+?) — 보강 [A-Z]\d? (?=답안카드)", r"\1\2 "), (r"(?m)^(# )(?:\d\d )?(.+?)(?: \(보강 [A-Z](?:-?\d)?\)| v[\d.]+ \(S/A/B[^)]*\))$", r"\1\2"),
)]


# 바꾼 이름 뒤의 조사(을/를 …)를 새 이름의 받침에 맞춘다. 숫자는 읽는 소리로 본다
JOSA = re.compile(r"(으로|은|는|이|가|을|를|과|와|로)(?![가-힣])")
PAIRS = {"은": "은는", "는": "은는", "이": "이가", "가": "이가", "을": "을를", "를": "을를", "과": "과와", "와": "과와"}
TAIL = {"0": 21, "1": 8, "3": 16, "6": 1, "7": 8, "8": 8}


def swap(rx: re.Pattern, to, text: str) -> str:
    out, at = [], 0
    for m in rx.finditer(text):
        new = to(m) if callable(to) else m.expand(to)
        out += [text[at:m.start()], new]
        at = m.end()
        j = JOSA.match(text, at)
        last = new[-1:]
        if j and re.match(r"[가-힣\d]", last):
            tail = TAIL.get(last, 0) if last.isdigit() else (ord(last) - 0xAC00) % 28
            out.append(("로" if tail in (0, 8) else "으로") if j[1] in ("로", "으로") else PAIRS[j[1]][0 if tail else 1])
            at = j.end()
    return "".join(out) + text[at:]


# 글이 아닌 곳(코드 묶음·링크 주소·꾸밈)은 다듬지 않는다
RAW = r"(?s:```.*?```)|\]\([^)\s]*\)|(?s:<style\b.*?</style>)"


def table_marks(text: str) -> str:
    """별표: 제목이 이미 '제11호' 이면 항목의 '11. 가. :' 은 '가.' 로. 시행령: 잇달아 나오는 '18호 가목 :' 은 '18호' 아래 목으로.
    비고의 '1 :' 은 '1.' 로, '개정 : <신설 …>' 은 '신설 : …' 로. 절차: '[전략] ① …' 은 '전략' 아래 번호로 묶는다."""
    out, no, ho, flow = [], "", "", None
    text = re.sub(r"(?m)^- 개정 : <(개정|신설) ([^<>]+)>$", r"- \1 : \2", text)
    text = re.sub(r"(?m)^- (\d) : (?=\S)", r"- \1. ", text)
    text = re.sub(r"(?m)^( *- )([①-⑳㉑-㉟] .+\]) (?=[①-⑳㉑-㉟] )", r"\1\2\n\1", text)
    for line in text.split("\n"):
        if hit := re.match(r"( *)- \[([^\]]+)\] (?=[①-⑳㉑-㉟] )", line):
            flow = hit[1]
            out.append(f"{flow}- {hit[2]}")
            line = f"{flow}- {line[hit.end():]}"
        if flow is not None and re.match(rf"{flow}- [①-⑳㉑-㉟] ", line):
            out.append("  " + line)
            continue
        flow = None
        if line.startswith("#"):
            hit = re.match(r"#+ 제(\d+(?:의\d+)?)호 ", line)
            no = hit[1] if hit else ""
        if no:
            line = re.sub(rf"^( *- ){no}\. ([가-하]\.) : ", r"\1\2 ", line)
        hit = re.match(r"( *)- (\d+호) ([가-힣]목(?: :)? .+)", line)
        if hit and hit[2] != ho:
            out.append(f"{hit[1]}- {hit[2]} 각 목")
        ho = hit[2] if hit else ""
        out.append(f"{hit[1]}  - {hit[3]}" if hit else line)
    return "\n".join(out)


def tidy(text: str) -> str:
    parts = re.split(f"({RAW})", text)
    for i in range(0, len(parts), 2):
        for rx, to in READ:
            parts[i] = swap(rx, to, parts[i])
    return re.sub(rf"({RAW}|`[^`\n]+`)|{COLON.pattern}", lambda m: m[1] or f"{m[2]} :{m[3]} ", "".join(parts))


def to_html(text: str, anchor: str | None = None, prefix: str = "", runs: bool = True) -> str:
    """이 노트들이 쓰는 문법(제목·중첩 목록·표·인용·코드·문단)만 바꾼다.

    anchor 는 제목(##)에서 번호를 잡는 정규식이고, 그 제목에 id=prefix+번호 를 단다(없으면 차례대로 h1, h2 …).
    제목이 셋 이상이면 맨 앞에 목차를 붙인다."""
    text = table_marks(tidy(text))
    text = re.sub(r"\A---\n.*?\n---\n|<!--.*?-->|^\|\s*$", "", text, flags=re.S | re.M)
    body: list[str] = []
    links: list[str] = []
    stack: list[tuple[int, str]] = []
    ends: list[str] = []  # 열려 있는 항목을 닫는 태그(stack 과 짝)
    title, tbl, code, outline = "", [], None, False

    def close(to: int = -1) -> None:
        while stack and stack[-1][0] > to:
            body.append(f"{ends.pop()}</{stack.pop()[1]}>")

    def leave() -> None:
        """목록과 'Ⅰ.' 구간을 모두 닫는다."""
        nonlocal outline
        close()
        if outline:
            body.append("</div>")
        outline = False

    lines = [*text.splitlines(), ""]
    for i, line in enumerate(lines):
        if code is not None:
            if line.startswith("```"):
                body.append(f'<pre data-region="옆으로 밀어 보는 글">{html.escape(chr(10).join(code))}</pre>')
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("|"):
            tbl.append(line)
            continue
        if tbl:
            close()
            t = tables("\n".join(tbl))
            need(len(t) == 1, f"표 형식 ({tbl[0][:40]})")
            css, attr = columns(t[0]["head"], t[0]["rows"])
            rows = "".join("<tr>" + "".join(f"<td{k}>{inline(c)}</td>" for c, k in zip(r, css)) + "</tr>" for r in t[0]["rows"])
            name = html.escape("·".join(plain(c) for c in t[0]["head"][:3] if plain(c)))
            body.append(f'<div class="t" data-region="표 {sum(x.startswith('<div class="t"') for x in body) + 1} : {name}"><table{attr}><thead><tr>' + "".join(f"<th{k}>{inline(c)}</th>" for c, k in zip(t[0]["head"], css))
                        + f"</tr></thead><tbody>{rows}</tbody></table></div>")
            tbl = []
        li = re.match(r"( *)([-*]|\d+[.)]) (.+)", line)
        h = re.match(r"(#{1,5}) (.+)", line)
        ask = re.fullmatch(r"- 출제 유형 : (.+)", line)
        roman = ROMAN.fullmatch(line)
        if roman:
            leave()
            body.append(f'<h4 class="o"><span>{roman[1]}</span>{inline(roman[2])}</h4><div class="o">')
            outline = True
        elif ask:
            leave()
            body.append(f'<div class="ask"><b>출제 유형</b><p>{inline(ask[1])}</p></div>')
        elif li:
            depth, kind = len(li[1]), "ul" if li[2] in "-*" or li[2][-1] == ")" else "ol"
            close(depth)
            if stack and stack[-1][0] == depth and stack[-1][1] != kind:
                close(depth - 1)
            if stack and stack[-1][0] == depth:
                body.append(ends.pop())
            else:
                body.append(f"<{kind}>")
                stack.append((depth, kind))
            # 번호가 있으면 글머리표를 빼고 그 자리에 번호를 둔다(번호와 글머리표 중 하나만)
            item = li[3].removeprefix("※ ") if li[2] in "-*" else f"{li[2]} {li[3]}"
            item, run = split_run(item) if runs else (item, [])
            m = MARKER.fullmatch(item) if li[2] not in "-*" or NUMBERED.match(item) else None
            if m:
                no, rest = f"<b>{m[2]}</b>" if m[1] else m[2], inline(m[1] + m[3])
                top = re.fullmatch(r"\d+\.", m[2])
                mark = ' class="d"' if top else ""
                head = HEAD.fullmatch(m[3]) if top and not m[1] else None
                kw = KEYWORDS.fullmatch(m[3])
                if kw:
                    rest = f'<span class="h">{kw[1]}</span> :{keywords(kw[2])}'
                elif head:
                    rest = f'<span class="h">{inline(head[1])}</span>{inline(head[2])}'
                elif top and len(m[3]) <= 80 and re.match(rf" {{{depth + 1},}}([-*]|\d+[.)]) ", lines[i + 1]):
                    rest = f'<span class="h">{rest}</span>'
                body.append(f'<li class="n"><span{mark}>{no}</span><div>{rest}')
            else:
                kw = KEYWORDS.fullmatch(item)
                body.append(f"<li{' class="w"' if NUMBERED.match(item) else ''}>{f'{kw[1]} :{keywords(kw[2])}' if kw else inline(item)}")
            if run:
                body.append("<ul>" + "".join(f'<li class="n"><span>{no}</span><div>{inline(t)}</div></li>' for no, t in run) + "</ul>")
            ends.append("</div></li>" if m else "</li>")
        elif h:
            leave()
            lv, label, attr = len(h[1]), inline(h[2]), ""
            if lv == 1 and not title:
                title = plain(h[2])
            n = re.match(anchor, h[2]) if anchor and lv == 2 else None
            if n or lv == 2 and not anchor:
                at = f"{prefix}{n[1]}" if n else f"h{len(links) + 1}"
                attr = f' id="{at}"'
                links.append(nav_card(f"#{at}", label))
            body.append(f"<h{lv}{attr}>{label}</h{lv}>")
            if lv == 1 and "<!--nav-->" not in body:
                body.append("<!--nav-->")
        elif line.startswith("```"):
            leave()
            code = []
        elif line.startswith(">"):
            leave()
            if line[1:].strip():
                body.append(f"<blockquote>{inline(line[1:].strip())}</blockquote>")
        elif re.fullmatch(r"-{3,}", line):
            leave()
            body.append("<hr>")
        elif line.strip():
            leave()
            body.append(f"<p>{inline(line.strip())}</p>")
    leave()
    need(title and code is None, "문서 제목 또는 코드 묶음")
    page = group_sub("".join(body)).replace("</blockquote><blockquote>", "<br>").replace("<!--nav-->", f'<nav id="toc" aria-label="목차">{"".join(links)}</nav>' if len(links) > 2 else "")
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{DOC_CSS}</style></head><body><main>{page}</main></body></html>")


ARTICLE = re.compile(r'<li class="w">(제(\d+조(?:의\d+)?))\(((?:[^()]|\([^()]*\))+)\)')


def mark_articles(page: str, doc: str) -> tuple[str, list[dict]]:
    """법령 정리의 조문마다 위치(id=a24조)를 달고, 찾기에 쓸 목록을 만든다."""
    found = [{"doc": doc, "no": m[1], "title": html.unescape(re.sub(r"<[^>]+>", "", m[3])), "at": f"a{m[2]}"} for m in ARTICLE.finditer(page)]
    need(len(found) > 40 and len({a["at"] for a in found}) == len(found), f"{doc} 조문 목록")
    return ARTICLE.sub(lambda m: m[0].replace("<li ", f'<li id="a{m[2]}" ', 1), page), found


# 같은 것을 두 가지로 부르지 않게 화면 사본에서만 맞춘다
WEAK = ("취약 2과목", "약한 2과목")


def article_nav(page: str, found: list[dict]) -> str:
    """조문 목차. 장이 있는 법령은 장 목차 아래에, 없으면 이것이 목차다. 길어서 접어 둔다."""
    cards = "".join(f'<a href="#{a["at"]}"><i>{a["no"]}</i><b>{html.escape(a["title"])}</b></a>' for a in found)
    chapters = 'id="toc"' in page
    box = f'<details id="{"articles" if chapters else "toc"}"><summary>조문 {len(found)}개 목차</summary><nav aria-label="조문 목차">{cards}</nav></details>'
    page, n = re.subn(r'(<nav id="toc".*?</nav>)' if chapters else r"(</h1>)", lambda m: m[1] + box, page, count=1, flags=re.S)
    need(n == 1, "조문 목차")
    return page


# 근거의 줄 번호 표시([법 L12~L14, 령 L30]) → 조문. 줄 번호는 노트 사이의 약속이라 화면에서는 뜻이 없다
LAWS = {"법": ("act", "법", "01_환경영향평가법.md"), "령": ("decree", "영", "02_환경영향평가법_시행령.md"), "규": ("rule", "규칙", "03_환경영향평가법_시행규칙.md"),
        "별": ("decreetable", "영", "04_환경영향평가법_시행령_별표.md"), "규별": ("ruletable", "규칙", "06_환경영향평가법_시행규칙_별표.md")}
CITE = re.compile(r'<span class="src">\[([^\]<]+)\]</span>')


def where_line(text: str) -> list[tuple[str, str] | None]:
    """줄마다 (읽는 이름, 문서 안 위치). 조문 아래 줄은 그 조문, 항으로 시작하면 항까지."""
    out: list[tuple[str, str] | None] = [None]
    now, para = None, ""
    for line in text.split("\n"):
        if t := re.match(r"## \[(별표 ([\d의]+))\]", line):
            now, para = (t[1], f"t{t[2]}"), ""
        elif line.startswith("## "):
            now = None
        elif a := re.match(r"- 제(\d+조(?:의\d+)?)(\()?", line):
            now, para = a[2] and (f"제{a[1]}", f"a{a[1]}"), ""      # 괄호 제목이 없는 것은 삭제된 조문
        elif p := re.match(r"  - ([①-⑳])", line):
            para = f"제{ord(p[1]) - ord('①') + 1}항"
        elif re.match(r"  - ", line):
            para = ""
        out.append(now and (now[0] + (para if now[1][0] == "a" else ""), now[1]))
    return out


def cite_articles(page: str, lines: dict[str, list]) -> str:
    def one(m: re.Match) -> str:
        kind, seen = "", {}
        for part in m[1].split(","):
            x = re.fullmatch(r"\s*(?:(법|령|규별|규|별) )?L(\d+)(?:~L?(\d+))?\s*", part)
            need(x and (x[1] or kind), f"근거 표시 {m[0]}")
            kind = x[1] or kind
            doc, name, _ = LAWS[kind]
            hits = [h for h in lines[kind][int(x[2]):int(x[3] or x[2]) + 1] if h]
            need(hits, f"조문을 찾지 못한 근거 {m[0]}")
            if len({at for _, at in hits}) > 3:      # 여러 조문에 걸친 근거는 처음과 끝만
                seen[(doc, name, hits[0][1])] = [re.sub(r"제\d+항$", "", hits[0][0]) + "~" + re.sub(r"제\d+항$", "", hits[-1][0])]
                continue
            for label, at in hits:
                seen.setdefault((doc, name, at), []).append(label)
        refs = []
        for (doc, name, at), labels in seen.items():
            # 한 조문의 여러 항에 걸치면 조문까지만 적는다
            label = labels[0] if len(set(labels)) == 1 else re.sub(r"제\d+항$", "", labels[0])
            refs.append(link(f"open=doc/{doc}", f"{name} {label}", at))
        return '<span class="src">' + " ".join(refs) + "</span>"
    page = CITE.sub(one, page)
    page = re.sub(r'(?<=</a>)</span>\s*<span class="src">', " ", page)                       # 잇달아 나온 근거는 한 묶음으로
    page = re.sub(r'(<a class="r"[^>]*>[^<]*</a>)(?: \1)+', r"\1", page)                       # 같은 조문이 되풀이되면 한 번만
    page = re.sub(r'\s*(<span class="src">(?:(?!</span>).)*</span>)([.)])', r"\2 \1", page)   # 마침표·닫는 괄호는 근거 앞 글에 붙인다
    # 항목에 근거가 하나뿐이고 맨 끝이면 end: 폰에서 그것만 아랫줄에 따로 둔다. 글 사이의 근거는 이어서 읽힌다
    parts = re.split(r"(</?(?:li|p|t[dh]|div|[uo]l|h\d|blockquote)\b[^>]*>)", page)
    return "".join(x.replace('class="src"', 'class="src end"') if x.count('class="src"') == 1 and x.rstrip().endswith("</a></span>") else x for x in parts)


# 실행지의 문제 번호와 표시를 탭(EiaToday·useEiaDay)과 같은 말로
SUBJECT = {"정": "정책 ", "국": "국토 ", "실": "실무 ", "제": "제도 ", "__": "__ "}


def same_words(page: str) -> str:
    page = re.sub(r"(정|국|실|제|__)-([단논])(?![가-힣])", lambda m: SUBJECT[m[1]] + {"단": "단답", "논": "논술"}[m[2]], page)
    return re.sub(r"「모의」|(?<=>)모의(?= · )|(?<=점 · )모의", "자체 제작 문제", page)


# 옅어서 글자로 읽기 어려운 원본 색(흰 바탕과 옅은 녹색 바탕에서 4.5:1 미만) → 글자일 때 쓸 색
TEXT = {"#5f8f74": "label", "#aaa": "muted", "#bbb": "muted", "#ccc": "muted", "#9a9a9a": "muted"}

# 폰: 가로로 늘어놓은 도식을 세로로 쌓아 옆으로 밀지 않고 읽게 한다. 화살표는 아래를 향한다
PHONE_CSS = """
html{--min:.8125rem;--pt:.115rem}body{margin:0 auto;padding:14px 12px;word-break:keep-all;overflow-wrap:anywhere}main{--z:1}section .body{padding:8px 10px 10px}
h2{flex-wrap:wrap;gap:2px 8px}
.ln,.mf,.rc,.tl,.br,.zn,.tr{min-width:0}
:is(.ln,.mf,.rc,.tr,.cg,.gc,.hx,.pi,.zn,.ly,.nm,.sz,.fm) :is(b,small,span){white-space:normal}
:is(.ln-row,.ln-flow,.mf-row,.rc,.rc-g,.cg-gate,.cg-tiers,.cg-cards,.tr,.pi,.gc-ex,.pn,.rt,.rt-band,.ly-r,.fm-r,.zn-in,.sz-body,.eq-r,.nm,.hx,.rc-nt){flex-direction:column;align-items:stretch}
:is(.ln-h,.ln-box,.ln-box.req,.mf-box,.mf-box.w,.rc-in,.rc-gh,.rc-it,.rc-out,.cg-st,.cg-q,.cg-yn,.cg-t,.cg-ch,.cg-cl,.tr-top,.tr-kids,.pi-p,.pi-f,.gc-ban,.gc-e,.gc-e.w,.pn-c,.rt-lab,.rt-s,.rt-g,.ly-h,.ly-c,.ly-g,.fm-h,.fm-it,.zn-c,.zn-e,.sz-area,.sz-road,.eq-l,.eq-f,.eq-n,.nm-c,.hx-n,.rc-nt div){flex:none!important;min-height:0}
:is(.ln-h,.rc-gh,.tr-top,.cg-ch,.rt-lab,.ly-h,.fm-h){border-radius:4px 4px 0 0;padding:5px 9px;align-items:flex-start;text-align:left}
:is(.ln-box,.mf-box,.rc-o,.cg-t,.rt-s){text-align:left;align-items:flex-start;padding:6px 9px}.cg-t span{align-self:flex-start}
.ln-row{margin-bottom:12px}.ln-flow{padding:6px 0 0}.ln-box.req b{text-align:left}.rc{gap:0}.rc-g{display:flex}.cg-q,.cg-st{align-self:flex-start}
:is(.ln-arr,.rc-arr,.pi-arr,.nm-arr){flex:none;flex-direction:row;justify-content:center;gap:10px;min-height:22px;padding:3px 0}.ln-arr span{margin:0}
:is(.ln-arr,.rc-arr,.pi-arr,.nm-arr) i,i.cg-r{transform:rotate(90deg)}i.cg-r{align-self:center;margin:3px 0}
.ln-band,.tl-band{display:block;padding:0}
.tr-stem{display:none}.tr-kids{margin-top:6px;padding-left:0}.tr-k:before,.tr-k:after{display:none}.tr-k{flex-wrap:wrap}.tr-k small.g{margin-left:0}
.rt-band{margin:6px 0 0}.rt-tk{flex:none;flex-direction:row;height:22px}.rt-tk i{height:2px;width:auto}.rt-tk b{padding:0 6px}.rt-g{align-self:flex-start;padding:4px 0 0}
.sz-road{border-left:0;border-top:1px dashed var(--edge);padding:8px 0 0}.ly-g{padding:0 9px 5px}.fm-it{padding:5px 0 3px}.eq-l{text-align:left}
.tl{display:block;border-left:3px solid var(--edge);margin-left:6px;padding-left:18px}
.tl-seg,.tl-pt{align-items:flex-start;text-align:left;padding:5px 0;position:relative}.tl-seg .bar{display:none}.tl-pt i{position:absolute;left:-27px;top:8px;margin:0}.tl-pt b{white-space:normal}
.hx-line{display:none}.hx{border-left:3px solid var(--edge);margin-left:6px;padding-left:18px}.hx-n{align-items:flex-start;text-align:left;padding:5px 0}.hx-n>i{position:absolute;left:-26px;top:9px;margin:0}.hx-n.cur{margin-left:-8px;padding-left:8px}.hx-n.cur>i{left:-19px}
.br-lg,.br-note{padding-left:0;flex-wrap:wrap;white-space:normal}.br-row,.gt-row{flex-wrap:wrap}.br-n,.gt-n{flex:0 0 100%;text-align:left;padding:4px 0 1px}.br-g{flex:0 0 22%;white-space:normal}.br-a.nar{position:relative;margin-right:calc(var(--c)*.62em + 10px)}.br-a.nar span{position:absolute;left:100%;padding:0 0 0 6px;color:var(--brand)}:is(.br-ax .br-n,.gt-ax .gt-n){display:none}
.gt-tr{margin-right:5.5em}.gt-ax .gt-tr{height:46px}.gt-ax span.c{white-space:nowrap}.br-ax .br-tr{height:1.7em}.br-ax .br-tr span[style^="left:0"]{transform:none}.gt-ax em[style^="left:0"]{transform:none}.gt-tr:has(>.gt-fl){height:auto;padding-top:20px}:is(.gt-fl,.gt-pt,.gt-pl){position:static;display:block;width:auto!important;height:auto;border:0;background:none;text-align:left;white-space:normal;font-size:max(calc(7.8*var(--pt,1pt)),var(--min,0px));line-height:1.5;font-weight:700;color:var(--eia)}:is(.gt-pt,.gt-pl){display:inline}.gt-pl br{display:none}
@media(max-width:360px){.gt-ax em.y:nth-of-type(3){display:none}}.sc-tr{flex-direction:column}.sc-s{flex:none!important;text-align:left}.sc-ax{height:auto}.sc-ax span{display:none}.sc-ax em{position:static;transform:none;white-space:normal}.sc{margin-bottom:8px}
.nb-g{grid-template-columns:repeat(2,minmax(0,1fr))!important}.nm-v{align-items:flex-start;text-align:left;padding:4px 9px}.nm-h{text-align:left;padding:3px 9px}
.aq-n{flex-basis:29%;padding:2px 6px 2px 0}.aq-u,.st-c span{white-space:normal}.aq-u{min-width:0;word-break:keep-all}.aq-c{min-width:0}.st-v{flex:0 0 auto;min-width:4.4em;max-width:38%;overflow-wrap:anywhere}.sub{overflow-wrap:anywhere}.st-tr{flex-basis:14%}.st-c span{overflow-wrap:anywhere}.eq-t :is(b,small){white-space:normal;overflow-wrap:anywhere}:is(.ln-band,.tl-band) span{display:block;white-space:normal}:is(.ln-band,.tl-band):before,:is(.ln-band,.tl-band):after{display:none}.aq-c span{min-width:0;padding:1px 3px;white-space:nowrap}
table.cmp,table.cmp tbody,table.cmp tr,table.cmp td{display:block}table.cmp thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
table.cmp tr{border:1px solid var(--line);margin-bottom:8px}table.cmp td,table.cmp td:first-child{width:auto!important;border:0;padding:5px 9px;white-space:normal}table.cmp td:first-child{background:var(--tint)}
table.cmp td[data-h]{border-top:1px solid var(--line)}table.cmp td[data-h]:before{content:attr(data-h);display:block;font-weight:700;color:var(--label)}
table.cmp td.s:before{color:var(--sea)}table.cmp td.h:before{color:var(--eia)}table.cmp td.m:before{color:var(--small)}
.nb-i span{width:1.7em;height:1.7em}.aq-c{overflow-wrap:normal;word-break:keep-all}section{container-type:inline-size}
.rc-nt span{display:inline-block}
@container (max-width:26rem){.aq-r{flex-wrap:wrap}.aq-n,.aq-hd .aq-n{flex:1 1 calc(100% - 9em);box-sizing:border-box;text-align:left;padding:4px 6px 2px}.aq-u{flex:0 0 9em;justify-content:flex-end;box-sizing:border-box;padding-right:6px;white-space:nowrap}.aq-hd .aq-u{padding-right:6px}.aq-c{order:1;flex:1 1 11%}.mf-lg{flex-direction:column;align-items:flex-start;gap:4px}.mf-lg-n{margin-left:0}.rc-it>.rc-c{flex:1 1 44%;box-sizing:border-box}}
@container (max-width:20rem){.br-a.nar{margin-right:calc(var(--c)*.66em + 10px)}.br-ax{display:none}.br-g{flex-basis:100%;box-sizing:border-box;padding-left:0}.br-tr{flex:0 0 calc(100% - 56px)}.br-tr span{white-space:nowrap}.br-a{justify-content:flex-start;padding-left:4px;box-sizing:border-box}.br-a.nar{padding-left:0}}
@container (max-width:14rem){.aq-c{padding:3px 1px}.aq-c span{padding:1px 0;letter-spacing:-.06em}.rc-it>.rc-c{flex:0 0 100%}.st-r{flex-wrap:wrap}.st-c{flex:0 0 100%;padding-left:0}.br-a,.br-x{height:1.6rem}.br-n,.gt-n{overflow-wrap:anywhere}.aq-hd .aq-c{font-size:.7rem}.gt-ax,.sc-ax{display:none}.gt-tr{height:auto;padding-top:20px}:is(.gt-l,.gt-pl){position:static;display:block;white-space:normal}.nb-g{grid-template-columns:minmax(0,1fr)!important}.aq-u{flex:0 0 100%;justify-content:flex-start;padding:0 6px 4px}.br-n b,.gt-n b{white-space:normal;overflow-wrap:anywhere}.br-tr{height:auto;flex-basis:100%;margin-right:0;flex-wrap:wrap}.br-tr em{margin-left:0;flex:0 0 100%}}
"""


def readable_page(page: str, scale: float, phone: str = "") -> str:
    """인쇄용 원본을 화면에서 읽는 사본으로: 색은 이름표로 바꾸고, 화면에서만 글자를 키운다(인쇄 크기는 그대로)."""
    def paint(css: str) -> str:
        css = re.sub(r"(?<![-\w])color:(" + "|".join(TEXT) + r")\b", lambda m: f"color:var(--{TEXT[m[1]]})", css)
        css = re.sub(r"background:#5f8f74(?=[;}])", "background:var(--label)", css)                    # 흰 글자가 놓이는 진한 녹색
        css = re.sub(r"(background:#9fc0ad;(?:[^{}]*;)?)color:#fff\b", r"\1color:var(--brand)", css)    # 옅은 녹색 위에는 짙은 글자
        left = set(re.findall(r"#[0-9a-f]{3,6}\b", css)) - set(COLOR)
        if left:
            print(f"참고: 색 이름표에 없는 색 {sorted(left)}")
        css = re.sub(r"#[0-9a-f]{3,6}\b", lambda m: COLOR.get(m[0], m[0]), css)
        css = re.sub(r"font-size:([\d.]+)pt", r"font-size:max(calc(\1*var(--pt,1pt)),var(--min,0px))", css)   # 화면에서는 12px 이상, 브라우저 글자 크기를 따른다
        return re.sub(r"font-size:([\d.]+(?:em|px))", r"font-size:max(\1,var(--min,0px))", css)
    page = re.sub(r"(<style>)(.*?)(?=</style>)", lambda m: m[1] + paint(m[2]), page, flags=re.S)
    page = re.sub(r'(style=")([^"]*)', lambda m: m[1] + paint(m[2]), page)
    # 머리말의 문항 번호 나열(23·25·31…)은 가운뎃점 뒤에서만 줄을 바꾼다
    page = re.sub(r"(?<=\d의\d)·(?=\d)", "·<wbr>", page)
    page = re.sub(r"(<p class=\"?sub\"?>)(.*?)(?=</p>)", lambda m: m[1] + re.sub(r"(?<=\d)·(?=\d)", "·<wbr>", m[2]), page, flags=re.S)
    # 폰에서 수치가 막대보다 길어지는 짧은 막대 → 수치를 막대 오른쪽에 둔다
    page = re.sub(r'class=br-a style="width:([\d.]+)%"><span>([^<]*)', lambda m: f'class="br-a nar" style="width:{m[1]}%;--c:{math.ceil(sum(.5 if c in ',. ' else 1.6 if c >= '가' else 1 for c in m[2]))}"><span>{m[2]}' if float(m[1]) < 38 else m[0], page)
    page = re.sub(r'class="br-a nar"( style="width:([\d.]+)%;--c:(\d+)")', lambda m: f'class="br-a nar nab"{m[1]}' if float(m[2]) * 3.6 < int(m[3]) * 8 + 10 else m[0], page)   # 넓은 화면에서도 모자라는 막대
    page = re.sub(r"</div>(<span class=gt-pl[^>]*>[^<]*)<br>", r" </div>\1 <br>", page)   # 폰에서 한 줄로 이을 때 띄어쓰기
    return page.replace("</head>", "<style>%s@media screen{:is(.ln-arr,.rc-arr,.nm-arr,.pi-arr) i,i.cg-r,.br-a,.br-x,.sz-b,.st-b,.st-ax i,.tl-pt i{forced-color-adjust:none}html{--pt:.08333rem;--min:%.4frem}:where(small){font-size:max(.83em,var(--min))}"
                        ".gt-fl{letter-spacing:-.04em}html{background:var(--soft)}body{box-sizing:border-box;max-width:860px;margin:24px auto;padding:28px 34px;background:var(--page);box-shadow:0 1px 6px rgba(0,0,0,.12);font-family:Pretendard,-apple-system,BlinkMacSystemFont,system-ui,Roboto,sans-serif}"
                        "body{word-break:keep-all;overflow-wrap:break-word}.sc-s{box-sizing:border-box}main{--z:%s;zoom:var(--z);max-width:none;margin:0}h1{font-size:calc(1.5rem/var(--z));line-height:1.35}"
                        ".br-x span{background:var(--page);padding:0 4px;border-radius:2px;line-height:1.15}"
                        # 막대는 눈금 비율 그대로(옆 글자에 밀려 줄지 않게), 글자는 오른쪽 여백에
                        ".br-a,.br-x,.pn-b{flex-shrink:0;box-sizing:border-box}.br-tr{margin-right:56px}.pn-tr{padding-right:100px}"
                        ".br-a.nab{position:relative;margin-right:calc(var(--c)*.62em + 10px)}.br-a.nab span{position:absolute;left:100%%;padding:0 0 0 6px;color:var(--brand)}"
                        # 갈래선은 칸마다 한 줄씩
                        ".tr-stem.tr-stem{flex:0 0 13px;align-self:center;height:2px;margin:0;border:0;background:var(--mid)}.tr-kids{padding-left:13px}.tr-k{position:relative}"
                        ".tr-k:before,.tr-k:after{content:'';position:absolute;left:-14.5px;background:var(--mid)}.tr-k:before{top:calc(50%% - 1px);width:13px;height:2px}.tr-k:after{top:-5px;bottom:-5px;width:2px}"
                        ".tr-k:first-child:after{top:50%%}.tr-k:last-child:after{bottom:50%%}.rc-in{justify-content:center}}"
                        "@media screen and (max-width:54em){body{margin:0 auto;padding:14px 12px}%s}</style></head>" % (ROOT, .753 / scale, scale, phone.replace("\n", "")), 1)


def label_cells(m: re.Match) -> str:
    """비교표의 칸마다 열 이름을 달아, 폰에서 표를 행 묶음으로 펼쳐도 어느 열인지 보이게 한다."""
    heads = re.findall(r"<th(?: class=\"?(\w+)\"?)?>(.*?)</th>", m[0])
    def row(r: re.Match) -> str:
        n = iter(range(99))
        def cell(c: re.Match) -> str:
            i = next(n)
            if not i:
                return '<td role="rowheader"' + c[1]
            kind, name = heads[i]
            tag = f' data-h="{html.escape(plain(re.sub("<[^>]+>", "", name)))}"'
            cls = f' class="{kind}"' if kind in ("s", "h", "m") and "class=" not in c[1] else ""
            return f'<td role="cell"{tag}{cls}{c[1]}'
        return '<tr role="row">' + re.sub(r"<td((?: [^>]*)?>)", cell, r[1])
    head, body = m[0].split("</thead>")
    head = head.replace("<table ", '<table role="table" ').replace("<thead>", '<thead role="rowgroup">').replace("<tr>", '<tr role="row">').replace("<th", '<th role="columnheader"').replace('<th role="columnheader"ead', "<thead")
    return head + "</thead>" + re.sub(r"<tr>(.*?)(?=</tr>)", row, body, flags=re.S)


# 요약서·실행지의 목차(인쇄본에는 넣지 않는다)
TOC_CSS = ("<style>#toc{display:none}@media screen{#toc{zoom:calc(1/var(--z));display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:14px 0 18px}"
           "#toc a{display:block;box-sizing:border-box;min-height:44px;padding:11px 13px;border:1px solid var(--card-line);border-radius:8px;background:#fff;color:var(--ink);font-size:.875rem;line-height:1.5;text-decoration:none}"
           "#toc i{display:block;font-style:normal;font-size:.75rem;font-weight:700;color:var(--label)}#toc b{display:block;color:#174332}#toc a:hover{background:#f4f8f5;border-color:#174332}"
           "#toc a:focus-visible,[data-region]:focus-visible{outline:2px solid #174332;outline-offset:2px}}"
           "@media screen and (max-width:640px){#toc{grid-template-columns:repeat(auto-fit,minmax(min(100%,8rem),1fr));gap:8px}#toc a{padding:11px}}</style></head>")


def toc_card(at: str, no: str, name: str) -> str:
    """목차의 박스 카드 하나(다른 문서의 nav_card 와 같은 모양)."""
    return f'<a href="#{at}"><i>{no}</i> <b>{name}</b></a>'


def foot_note(text: str) -> str:
    """꼬리말에서 작성·전환 기록은 빼고, 법령 기준과 약칭 설명만 남긴다."""
    text = swap(re.compile(r"검증표 ep\d\d(?:\((?:[^()]|\([^()]*\))*\))?"), "대본 검증표", text.replace("(검증표 ep02 대조)", ""))
    return " / ".join(x for x in re.split(r"\s+/\s+", text) if not re.search(r"오르카|HTML 전환|신규 작성", x))


def summary_page(page: str) -> str:
    """요약서 사본: 본문 영역과 옆으로 미는 상자를 키보드로 쓸 수 있게 한다. 상자 이름은 문항 번호로 구분한다."""
    page, n = re.subn(r"<body>(.*)</body>", r"<body><main>\1</main></body>", page, flags=re.S)
    page = re.sub(r'(<p class="?foot"?>)(.*?)(?=</p>)', lambda m: m[1] + foot_note(m[2]), page, flags=re.S)
    page = re.sub(r'(<p class="?leg"?>)(.*?)(?=</p>)', lambda m: m[1] + re.sub(r'<i class="sy \w">[^<]*</i> [^<(]*[^<( ]', r'<span style="white-space:nowrap">\g<0></span>', m[2]), page, flags=re.S)
    page = tidy(page).replace(" <small>()</small>", "")   # 근거가 비어 있는 괄호는 보이지 않게
    # 꼬리말의 날짜는 좁은 화면에서도 중간에서 나뉘지 않게
    page = re.sub(r'<p class="?foot"?>.*?</p>', lambda m: re.sub(r"\d{4}[.-]\d+[.-]\d+\.?", r'<span style="display:inline-block">\g<0></span>', m[0]), page, flags=re.S)
    page = re.sub(r"<table class=\"?cmp.*?</table>", label_cells, page, flags=re.S)
    heads = re.findall(r'<h2 id="(q\d+)"[^>]*><span class="?h2t"?>(.+?)</span>', page)
    toc = '<nav id="toc" aria-label="목차">' + "".join(toc_card(at, *name.split(" · ", 1)) for at, name in heads) + "</nav>"
    need(len(heads) == 10, f"요약서 문항 {len(heads)}개")
    page = page.replace("<section>", toc + "<section>", 1).replace("</head>", TOC_CSS, 1)
    need('id="toc"' in page, "요약서 목차")
    page = page.replace("전략환경영향평가항목등", "전략환경영향평가<wbr>항목등")
    page = re.sub(r'(<span class="?h2t"?>[^<]*?)(PM-[\d.]+)', r'\1<span style="white-space:nowrap">\2</span>', page)
    parts = re.split(r"(<div class=\"?body\"?>)", page)
    for i in range(1, len(parts), 2):
        no = re.findall(r'id="q(\d+)"', parts[i - 1])
        name = f"제{no[-1]}문 내용" if no else f"내용 {i // 2 + 1}"
        parts[i] = f'<div class="body" data-region="{name}">'
    need(n == 1 and len(parts) > 1, "요약서의 본문 영역")
    return readable_page("".join(parts), 1.16, PHONE_CSS)


def sheet_page(page: str) -> str:
    """실행지 사본: 문서 제목(h1)이 없으므로 화면 낭독기용으로 하나 두고, 그 아래 제목을 한 단계씩 올린다."""
    title = re.search(r"<title>(.+?)</title>", page)
    need(title and "<main>" in page and "<h1" not in page and "<h2" not in page, "실행지의 제목과 본문 영역")
    page = re.sub(r"(?<=[</ .{},])h([34])(?=[ >{,.:])", lambda m: f"h{int(m[1]) - 1}", page)
    page = re.sub(r"(?m)^h4(?=[ {])", "h3", page)
    h1 = f'<h1 style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)">{title[1]}</h1>'
    page = same_words(page)
    days = re.findall(r'<section class="sheet front"><div class=hd><b>(.+?)</b>\d{4}-(\d\d)-(\d\d)\((.)\)', page)
    need(len(days) == 5, "실행지 앞면 5장")
    n = iter(range(1, 6))
    page = re.sub(r'<section class="sheet front">', lambda m: f'<section class="sheet front" id="d{next(n)}">', page)
    toc = '<nav id="toc" aria-label="목차">' + "".join(toc_card(f"d{i}", f"{int(mm)}/{int(dd)}({w})", name.split(" · ", 1)[1]) for i, (name, mm, dd, w) in enumerate(days, 1)) + "</nav>"
    k = iter(range(1, 99))
    page = re.sub(r"<table\b.*?</table>", lambda m: f'<div class="t" data-region="표 {next(k)}">{m[0]}</div>', page, flags=re.S)
    # 좁은 화면과 큰 글자에서는 표만 옆으로 밀린다. 인쇄 모양은 그대로
    page = page.replace("</head>", "<style>@media screen{.t{overflow-x:auto}.sheet>*,.st>*,.d5b>*,.d5q>*{min-width:0}.sheet th,.sheet td{white-space:normal!important}.sheet{overflow-wrap:anywhere}"
                        ".sheet th,.sheet td{overflow-wrap:break-word}.tb{flex-wrap:wrap}.tb div{min-width:max-content;padding-inline:4px}.q h2{flex-wrap:wrap;column-gap:12px}@media(max-width:640px){.flow{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}.flow div:nth-child(3n+1):before{content:none}}.tg:focus-visible+.ui{outline:3px solid var(--brand)!important;outline-offset:2px}}</style></head>", 1).replace("</head>", TOC_CSS, 1)
    return readable_page(page.replace("<main>", "<main>" + h1 + toc, 1), 1.05)


def link(target: str, label: str, at: str = "", tip: str = "") -> str:
    """다른 자료로 가는 링크. 'eia:' 는 탭(src/lib/eiaStudy.ts)이 문서를 열 때 탭 주소로 바꾼다."""
    at = f"&amp;at={at}" if at else ""
    tip = f' title="{html.escape(tip)}"' if tip else ""
    return f'<a class="r" href="eia:{target}{at}" target="_blank" rel="noopener"{tip}>{label}</a>'


# 다른 문서를 가리키는 이름. 앞은 글 속 어디서나, 뒤는 표 칸 전체가 그 이름일 때만 링크로 바꾼다
NAMES = {"학습계획 v4": "plan", "핵심카드 20장": "cards", "보강 5개 분야 핵심자료": "extra", "제1~28회_필기_출제지도": "exams",
         "환평_2주차_4과목_진단_문제지": "diag", "환평_2주차_4과목_진단_채점표": "diagkey", "100선_목차": "items",
         "05_환경영향평가_답안뼈대카드": "cards", "환평_보강5개분야_핵심학습자료": "extra",
         "제1~28회_기출_빈도분석": "trend", "환평_주차별_진도기록": "weeks", "환평_일일진도원장": "ledger", "60분판_첫주실행지": "sheet",
         **{name: f"law{k}" for k, name in LAWCARD.items()}}
CELLS = {"답안작성기준": "open=doc/answer", "과목 지도": "tab=materials", "100선 요약서": "open=doc/items",
         "보강 5개 분야": "open=doc/extra", "실행지": "open=doc/sheet"}


def link_refs(page: str, me: str, where: dict[str, dict[int, tuple[str, str, str]]]) -> str:
    """본문의 '100선 5·75', '카드 3', '보강5 §1·2' 번호와 자료 이름을 링크로 바꾼다. 제목·코드·기존 링크는 그대로 둔다."""
    rx = re.compile(r"(100선 |카드 |보강5 §)(\d+(?:[~·]\d+)*)(?![\d장항])|" + "|".join(map(re.escape, NAMES)))

    def one(kind: str, n: str) -> str:
        hit = where[kind].get(int(n))
        return link(hit[0], n, hit[1], hit[2]) if hit else n

    def sub(m: re.Match) -> str:
        if m[1]:
            refs = re.sub(r"\d+", lambda n: one(m[1], n[0]), m[2])
            return m[1] + (f'<span class="rs">{refs}</span>' if refs.count("<a ") > 1 else refs)   # 나란한 번호는 겹치지 않게 벌린다
        name = re.sub(r"^(?:환평|\d+)_", "", m[0]).replace("_", " ")  # 파일 이름 대신 읽는 이름
        return name if NAMES[m[0]] == me else link(f"open=doc/{NAMES[m[0]]}", name)

    out, skip = [], ""
    for part in re.split(r"(<[^>]+>)", page):
        tag = re.match(r"<(/?)(\w+)", part)
        if tag and not skip and not tag[1] and tag[2] in ("title", "style", "a", "pre", "code", "h1", "h2", "h3", "h4"):
            skip = tag[2]
        elif tag and tag[1] and tag[2] == skip:
            skip = ""
        elif not tag and not skip:
            part = link(CELLS[part], part) if part in CELLS else rx.sub(sub, part)
        out.append(part)
    return "".join(out)


LONG_TABLE = re.compile(r'<div class="t" data-region="([^"]+)">(<table[^>]*><thead>.*?</thead><tbody>)(.*?)</tbody></table></div>')


def cut_table(m: re.Match) -> str:
    """수백 줄짜리 표는 50줄 안팎으로 나누고 머리글을 되풀이한다."""
    rows = re.findall(r"<tr>.*?</tr>", m[3])
    need("".join(rows) == m[3], f"표의 줄 ({m[1]})")
    size = math.ceil(len(rows) / max(1, round(len(rows) / 50)))
    return "<!--part-->".join(f'<div class="t" data-region="{m[1]}{f", {i // size + 1}번째 묶음" if len(rows) > size else ""}">{m[2]}{"".join(rows[i:i + size])}</tbody></table></div>'
                              for i in range(0, len(rows), size))


def split_parts(page: str) -> str:
    """h2 에서 다음 h2 까지를 한 묶음으로 감싼다."""
    head, *rest = re.split(r"(?=<h2[ >])", page)
    body, tail = rest[-1].split("</main>")
    need(all(p.count("<div") == p.count("</div>") for p in [*rest[:-1], body]), "장마다 닫힌 상자")
    cut = [x for p in [*rest[:-1], body] for x in LONG_TABLE.sub(cut_table, p).split("<!--part-->")]
    size = lambda p: len(re.sub(r"<[^>]+>", "", p))  # 그리기 전 높이를 글자 수로 어림해 스크롤 막대가 튀지 않게
    return head + "".join(f'<div class="part" style="--n:{size(p)}">{p}</div>' for p in cut) + "</main>" + tail


CHAPTER = r"제(\d+(?=장(?!의))|\d+장의\d+)"
TABLE = r"\[별표 ([\d의]+)\]"


# 찾기에서 본문을 보지 않는 문서 — 대본(요약서와 같은 내용), 제목만 모은 목차, 기록, 쓰기 전에 보면 안 되는 답
NO_FIND = re.compile(r"script|check|items$|topics$|start$|weeks$|ledger$|sheet$|diagkey$|mock$")


def find_rows(name: str, page: str) -> list[dict]:
    """문서 본문을 위치표(id)마다 한 토막으로 자른다. 찾기 화면이 토막의 글을 보이고 그 위치로 연다."""
    body = re.sub(r"(?s)<(style|script|title|nav|h1)\b.*?</\1>", " ", page)
    body = re.sub(r"(</\w+>)(?=<\w)", r"\1 ", body)  # 나란한 칸과 꼬리표가 한 낱말로 붙지 않게
    text = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</?(?:p|li|ul|ol|td|th|tr|table|div|section|h\d|br|dt|dd)\b[^>]*>", " ", s)))).strip()
    cuts = [(m.start(), m[1]) for m in re.finditer(r'<(?:h2|section|li)\b[^>]*?\bid="([^"]+)"[^>]*>', body)]
    out = []
    for (a, at), (b, _) in zip([(0, ""), *cuts], [*cuts, (len(body), "")]):
        part = body[a:b]
        h = re.match(r"(?s)(?:<section[^>]*>\s*)?<h2[^>]*>(.*?)</h2>", part)
        full = text(part[h.end():] if h else part)
        law = re.match(r"제\d+조(?:의\d+)?\([^)]*\)", full)
        head = text(re.sub(r"(?s)<span class=tags>.*?</span>(?=\s*$)", "", h[1])) if h else law[0] if law else ""
        if full and (at or len(full) > 40):
            out.append({"open": name, "at": at, "head": head, "text": full[len(head):].lstrip(" :") if law and not h else full})
    return out


# ── 200주제 카드의 도식 ─────────────────────────────────────────
# 노트에는 글머리 목록으로 두고, 화면과 인쇄에서 그 자리에 도식으로 그린다. 목록의 모양을 보고 고르고,
# 목록 위의 표시로 바꿀 수 있다: <!--번호--> <!--흐름--> <!--목록--> <!--짝--> <!--구간 제목 | 0~60일 | 이름=20~60=설명 | …-->
ARROW = " → "
LABEL = re.compile(r"(\*\*.{1,40}?\*\*(?:\([^)]*\))?|[^:→*]{1,40}?) : (.+)")
TITLED = re.compile(r"(?m)^(\d+\) .+\n)?((?:<!--.+?-->\n)*)((?:- .+(?:\n|\Z)|  +- .+(?:\n|\Z))+)")


def fig_items(text: str) -> list[tuple[str, str, list[str]]]:
    """(번호, 글, 딸린 항목). 번호 줄이 있으면 그 아래 글머리는 딸린 항목이다."""
    out: list[tuple[str, str, list[str]]] = []
    numbered = re.search(r"(?m)^\d+\) ", text)
    for line in text.splitlines():
        if m := re.match(r"(\d+\)) (.+)", line):
            out.append((m[1], m[2], []))
        elif m := re.match(r"( *)- (.+)", line):
            if (m[1] or numbered) and out:
                out[-1][2].append(m[2])
            else:
                out.append(("", m[2], []))
    return out


def fig_text(s: str) -> str:
    return inline(tidy(s))


def fig_label(s: str) -> tuple[str, str]:
    m = LABEL.fullmatch(s)
    return (m[1].replace("**", ""), m[2]) if m else ("", s)


def fig_flow(s: str) -> str:
    def step(x: str) -> str:
        m = re.fullmatch(r"(.+?)(\([^()]*\))", x.strip())
        return f"<li>{fig_text(m[1])}<small>{fig_text(m[2][1:-1])}</small></li>" if m else f"<li>{fig_text(x.strip())}</li>"
    steps = s.split(ARROW)
    return f'<ol class="fg fl{" long" if len(steps) > 4 else ""}">{"".join(map(step, steps))}</ol>'


def fig_band(spec: str) -> str:
    """눈금 위의 구간. '이름=시작~끝=설명', 끝이 둘이면 뒤쪽은 옅게(연장)."""
    title, axis, *rows = (x.strip() for x in spec.split("|"))
    m = re.fullmatch(r"([\d.]+)~([\d.]+)(\D*)", axis)
    need(m and rows, f"구간 표시 ({spec[:40]})")
    lo, hi = float(m[1]), float(m[2])
    at = lambda x: round((x - lo) / (hi - lo) * 100, 2)
    out = []
    for r in rows:
        name, span, say = (r.split("=") + [""])[:3]
        cut = [float(x) for x in span.split("~")]
        need(lo <= cut[0] and cut == sorted(cut) and cut[-1] <= hi, f"구간 값 ({r})")
        bars = "".join(f'<i style="left:{at(a)}%;width:{round(at(b) - at(a), 2)}%"></i>' for a, b in zip(cut, cut[1:]))
        out.append(f"<li><span>{fig_text(name)}</span><u>{bars}</u><em>{fig_text(say or span + m[3])}</em></li>")
    return (f'<div class="fg bd"><b>{fig_text(title)}</b><ul>{"".join(out)}<li class="ax" aria-hidden="true"><span></span>'
            f"<u><span>{m[1]}{m[3]}</span><span>{m[2]}{m[3]}</span></u></li></ul></div>")


def fig_list(items: list, marks: str, top: bool) -> str:
    """항목의 모양에 맞는 도식. 도식이 더 낫지 않으면 빈 글."""
    if "<!--목록-->" in marks:
        return ""
    if len(items) == 1 and ARROW in items[0][1] and not fig_label(items[0][1])[0]:
        return fig_flow(items[0][1])
    if "<!--흐름-->" in marks:
        return fig_flow(ARROW.join(t for _, t, _ in items))
    pairs = [(*fig_label(t), kids) for _, t, kids in items]
    named = sum(bool(a or k) for a, _, k in pairs)
    if "<!--번호-->" in marks or named * 2 < len(pairs):
        if len(pairs) < 3:
            return ""
        no = lambda n: f"<i>{n}</i>" if "<!--번호-->" in marks else ""
        return '<ul class="fg cp">' + "".join((f'<li class="wide">{fig_flow(t)}</li>' if ARROW in t else f"<li>{no(n)}{fig_text(t)}</li>") for n, (_, t, _) in enumerate(items, 1)) + "</ul>"
    out = []
    for a, b, kids in pairs:
        if kids:
            rows = "".join(f"<p><em>{fig_text(x)}</em> {fig_text(y)}</p>" if x else f"<p>{fig_text(y)}</p>" for x, y in map(fig_label, kids))
            out.append(f"<li><b>{fig_text(a or b)}</b>{fig_text(b) if a else ''}{rows}</li>")
        elif ARROW in b:
            out.append(f'<li class="wide">{f"<b>{fig_text(a)}</b>" if a else ""}{fig_flow(b)}</li>')
        else:
            out.append(f"<li><b>{fig_text(a)}</b><span>{fig_text(b)}</span></li>" if a else f"<li><span>{fig_text(b)}</span></li>")
    return f'<ul class="fg {"rw" if top and all(a for a, _, _ in pairs) else "ct"}">{"".join(out)}</ul>'


def fig_fix(ask: str, fix: str) -> str:
    """문제점 → 개선방안. 번호가 같은 개수이거나 <!--짝--> 이면 한 줄씩 잇는다."""
    (h1, a), (h2, b) = (x.split("\n", 1) for x in (ask, fix))
    one, two = fig_items(a), fig_items(b)
    need(one and two, "문제점과 개선방안")
    pair = "<!--짝-->" in a or all(x[0] for x in one + two) and len(one) == len(two)
    need(not pair or len(one) == len(two), "문제점과 개선방안의 짝")

    def li(x) -> str:
        kids = "".join(f"<li>{f'<em>{fig_text(k)}</em> : ' if k else ''}{fig_text(t)}</li>" for k, t in map(fig_label, x[2]))
        return f"<li>{f'<b class="no">{x[0]}</b>' if x[0] else ''}{fig_text(x[1])}{f'<ul>{kids}</ul>' if kids else ''}</li>"
    rows = list(zip([[x] for x in one], [[x] for x in two])) if pair else [(one, two)]
    arrow = '<i aria-hidden="true">→</i>'
    return (f'<div class="fg pi{'' if pair else ' two'}{' deep' if any(x[2] for x in two) else ''}"><h3>{fig_text(h1[4:])}</h3><i></i><h3>{fig_text(h2[4:])}</h3>'
            + "".join(f'<div class="q"><ul>{"".join(map(li, x))}</ul></div>{arrow}<div><ul>{"".join(map(li, y))}</ul></div>' for x, y in rows) + "</div>")


def topic_page(text: str) -> str:
    figs: list[str] = []

    def hold(fig: str) -> str:
        figs.append(fig)
        return f"@@{len(figs) - 1}@@"

    def block(m: re.Match) -> str:
        title, marks, items = m[1] or "", m[2], m[3]
        fig = "".join(fig_band(x) for x in re.findall(r"<!--구간 (.+?)-->", marks))
        body = fig_list(fig_items(items), marks, not title)
        head = f"- {title}" if "**" in title or not title else re.sub(r"^(\d+\) )(.+?)(\([^()]*\))?\n", lambda t: f"- **{t[1]}{t[2]}**{t[3] or ''}\n", title)
        rest = "" if body else re.sub(r"(?m)^(?=.)", "  ", items) if title else items
        if not title:
            return (hold(fig + body) + "\n" if fig + body else "") + rest
        return head + (f"  - {hold(fig + body)}\n" if fig + body else "") + rest

    parts = re.split(r"(?m)^(?=##? )", re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).rstrip() + "\n")
    for i, part in enumerate(parts):
        if part.startswith("## 답안 뼈대"):
            subs = re.split(r"(?m)^(?=### )", part)
            k = next((n for n, x in enumerate(subs) if re.match(r"### \d\. 문제점", x)), 0)
            if k and k + 1 < len(subs) and re.match(r"### \d\. 개선방안", subs[k + 1]):
                subs[k:k + 2] = [hold(fig_fix(subs[k], subs[k + 1])) + "\n"]
            parts[i] = "".join(TITLED.sub(block, x) if x.startswith("###") else x for x in subs)
        elif part.startswith("## 꼭 외울"):
            def tiles(m: re.Match) -> str:
                cells = "".join(f"<li><span>{fig_text(a)}</span><b>{fig_text(b)}</b></li>" if a else f"<li><b>{fig_text(b)}</b></li>" for a, b in (fig_label(t) for _, t, _ in fig_items(m[3])))
                return hold(f'<ul class="fg nm">{cells}</ul>' + "".join(fig_band(x) for x in re.findall(r"<!--구간 (.+?)-->", m[2]))) + "\n"
            parts[i] = TITLED.sub(tiles, part)
        elif part.startswith("## 한눈에"):
            parts[i] = re.sub(r"(?m)^(?![|#<-]).+ → .+$", lambda m: hold(fig_flow(m[0])), part)
    page = to_html("".join(parts))
    page = re.sub(r"<ul><li>@@(\d+)@@</li></ul>|<p>@@(\d+)@@</p>", lambda m: figs[int(m[1] or m[2])], page)
    need("@@" not in page, "도식 자리")
    return page.replace("</head>", TOPIC_CSS + "</head>", 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=os.environ.get("EIA_VAULT"))
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--env", type=Path)
    ap.add_argument("--out", default=os.environ.get("EIA_STUDY_DIR", "~/.asuradb-eia"))
    a = ap.parse_args()
    need(a.vault, "EIA_VAULT 또는 --vault 로 노트 폴더를 지정하세요")
    v = Vault(Path(a.vault).expanduser())
    out = Path(a.out).expanduser()
    repo = Path(__file__).resolve().parent.parent
    need(repo not in [out.resolve(), *out.resolve().parents], "결과 폴더는 저장소 밖이어야 합니다")

    plan_p = v.one("00-Inbox/환평_학습계획_v*.md")
    weeks_p = v.one("90-일지/환평_주차별_진도기록.md")
    sheet_p = v.one("30-답안틀/환평_첫주실행지_60분판_*.md")
    items_p = v.one("10-개념/100선_목차.md")
    cards_p = v.one("40-법령요약/*답안뼈대카드.md")
    extra_p = v.one("10-개념/환평_보강5개분야_핵심학습자료.md")
    start_p = v.one("30-답안틀/환평_시작기준_v*.md")
    answer_p = v.one("30-답안틀/답안작성기준.md")
    print_p = v.one("30-답안틀/환평_첫주실행지_60분판_*.html")
    exams_p = v.one("80-참고/*필기_출제지도.md")
    map_ps = [p for d in sorted((v.root / "10-개념").iterdir()) if d.is_dir() for p in d.iterdir() if nfc(p.name) == "00_과목지도.md"]

    plan, weeks, sheet = parse_plan(v.read(plan_p)), parse_weeks(v.read(weeks_p).replace(*WEAK)), parse_sheet(v.read(sheet_p))
    items, eps = parse_items(v.read(items_p))
    cards = {int(n): plain(t) for n, t in re.findall(r"^## 카드 (\d+)\. (.+)$", v.read(cards_p), re.M)}
    maps = sorted((parse_map(v.read(p)) for p in map_ps), key=lambda x: x["period"])
    start = parse_start(v.read(start_p))

    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    sums = out / "sum"
    shutil.rmtree(sums, ignore_errors=True)
    sums.mkdir()
    episodes, scripts = [], {}
    for ep, name in sorted(eps.items()):
        tag = f"ep{ep:02d}"
        summary = v.glob(f"00-Inbox/환평_읽기자료_PDF/SUM_환평_{tag}_요약서.html")
        if summary:
            # 사본에만 문항 위치(id=q번호)를 달아 탭에서 그 문항으로 바로 열리게 한다
            page = re.sub(r"<h2(?=><span class=\"?h2t\"?>제(\d+)문)", r'<h2 id="q\1" style="scroll-margin-top:8px"', v.read(summary[0]))
            missing = [i["no"] for i in items.values() if i["ep"] == ep and f'id="q{i["no"]}"' not in page]
            need(not missing, f"{tag} 요약서에 없는 문항 {missing}")
            (sums / f"{tag}.html").write_text(summary_page(page), encoding="utf-8")
        # 이름순에서 'ep02-typecast.mp3' 가 '-날짜-r2' 뒤로 가므로 날짜판을 먼저 찾는다
        mp3 = v.glob(f"70-음원/{tag}-typecast-*.mp3") or v.glob(f"70-음원/{tag}-typecast.mp3")
        mine = [i for i in items.values() if i["ep"] == ep]
        audio, at = None, {}
        if mp3:
            audio = drive_url(mp3[-1])
            at = parse_chapters(v.read(mp3[-1].with_name(mp3[-1].stem + "-chapters.txt")), [i["no"] for i in mine])
        script = v.glob(f"60-대본/{tag}.md")
        if script:
            scripts[f"script{ep:02d}"] = to_html(script_text(v.read(script[0]), mine, at), r"(\d+)\.", "q")
        episodes.append({"ep": tag, "name": name, "summary": bool(summary), "script": bool(script), "audio": audio,
                         "date": next((x["date"] for x in plan["audio"] if x["ep"] == tag), None), "items": [i["no"] for i in mine]})

    law_ps = {re.search(r"보강([A-Z]\d?)", nfc(p.name))[1]: p for p in v.glob("40-법령요약/*보강*.md")}
    docs = out / "doc"
    shutil.rmtree(docs, ignore_errors=True)
    docs.mkdir()
    pages = {
        "start": to_html(v.read(start_p)), "answer": to_html(v.read(answer_p)), "plan": to_html(v.read(plan_p)),
        "cards": to_html(v.read(cards_p), r"카드 (\d+)\.", "c"),
        "extra": to_html(v.read(extra_p), r"(\d+)\.", "s"),
        "items": to_html(v.read(items_p)), "exams": to_html(v.read(exams_p), runs=False), "sheet": sheet_page(v.read(print_p)),
        **{f"law{k}": to_html(v.read(p)) for k, p in law_ps.items()},
        # 법령 정리: 장·별표로 가는 목차를 붙인다
        "act": to_html(v.read(v.one("40-법령요약/01_환경영향평가법.md")), CHAPTER, "ch"),
        "decree": to_html(v.read(v.one("40-법령요약/02_환경영향평가법_시행령.md")), CHAPTER, "ch"),
        "rule": to_html(v.read(v.one("40-법령요약/03_환경영향평가법_시행규칙.md"))),
        "decreetable": to_html(v.read(v.one("40-법령요약/04_환경영향평가법_시행령_별표.md")), TABLE, "t"),
        "ruletable": to_html(v.read(v.one("40-법령요약/06_환경영향평가법_시행규칙_별표.md")), TABLE, "t"),
        "compare": to_html(v.read(v.one("10-개념/환경영향평가제도/3종_평가_한눈비교.md"))),
        "diag": to_html(v.read(v.one("30-답안틀/환평_2주차_4과목_진단_문제지.md"))),
        "diagkey": to_html(v.read(v.one("30-답안틀/환평_2주차_4과목_진단_채점표.md"))),
        "mock": to_html(v.read(v.one("00-Inbox/환평_읽기자료_PDF/Q6_3과목_보완모의_6문제.md"))),
        "trend": to_html(v.read(v.one("80-참고/*기출_빈도분석_*.md"))),
        "weeks": to_html(v.read(weeks_p).replace(*WEAK)), "ledger": to_html(v.read(v.one("90-일지/환평_일일진도원장.md"))),
        **scripts,
    }
    # 일요일 주간점검 — 아직 없을 수 있다. 최근 것부터
    checks = []
    if (v.root / "30-답안틀/주간점검").is_dir():
        for p in reversed(v.glob("30-답안틀/주간점검/환평_주간점검_*.md")):
            d = re.search(r"_(\d{4})(\d\d)(\d\d)\.md$", nfc(p.name))
            if d:
                pages[f"check{''.join(d.groups())}"] = to_html(v.read(p))
                checks.append("-".join(d.groups()))
    # 200주제 카드와 원장 — 주제마다 한 장씩 늘어난다. 아직 없을 수 있다
    topics = []
    for d in sorted((x for x in (v.root / "10-개념").iterdir() if x.is_dir()), key=lambda x: nfc(x.name)):
        for p in v.glob(f"10-개념/{nfc(d.name)}/*.md"):
            if m := re.match(TOPIC + "_", nfc(p.name)):
                text = v.read(p)
                h = re.search(r"^# (?:N?\d+\. )?(.+)$", text, re.M)
                need(h and f"topic{m[1]}" not in pages, f"주제 카드 {m[1]}")
                pages[f"topic{m[1]}"] = topic_page(text)
                topics.append({"no": m[1], "title": plain(h[1]), "subject": nfc(d.name)})
    topics.sort(key=lambda t: t["no"])
    if book := v.glob("10-개념/환평_200주제_원장.md"):
        pages["topics"] = to_html(v.read(book[0]))
        lost = set(re.findall(r"eia:open=doc/(topic(?:\d{3}|N\d\d))\b", pages["topics"])) - pages.keys()
        need(not lost, f"원장이 가리키는 카드 {sorted(lost)}")
    # 파일 번호와 작업 꼬리표("08 …", "— 보강 A 답안카드 (1차 학습본)", "(보강 C)")는 화면에서 뺀다
    laws = {k: re.sub(r"(?: 답안카드)? \(1차 학습본\)$", "", re.search(r"<title>(.+?)</title>", pages[f"law{k}"])[1]) for k in law_ps}
    extra = {int(n): plain(t) for n, t in re.findall(r'^## (\d+)\. (.+?)(?: — .+)?$', v.read(extra_p), re.M)}
    where = {
        "100선 ": {n: (f"open=sum/ep{i['ep']:02d}", f"q{n}", i["title"]) for n, i in items.items()},
        "카드 ": {n: ("open=doc/cards", f"c{n}", t) for n, t in cards.items()},
        "보강5 §": {n: ("open=doc/extra", f"s{n}", t) for n, t in extra.items()},
    }
    for name in pages.keys() - {"sheet"}:        # 실행지는 인쇄용 원본 그대로
        pages[name] = link_refs(pages[name], name, where)
    # 시작 기준의 날짜 → 그날의 '오늘' 화면, 100선 목차의 제목 → 그 문항
    pages["start"] = re.sub(r"(<td[^>]*>)(\d{4}-\d\d-\d\d)(?=</td>)", lambda m: m[1] + link(f"d={m[2]}", f"{int(m[2][5:7])}/{int(m[2][8:])}"), pages["start"])
    pages["start"] = re.sub(r">[^<>]+<", lambda m: re.sub(r"보강5 §\s*", "보강 분야 ", read_dates(m[0])), pages["start"])
    pages["items"] = re.sub(r'(<li class="n"><span class="d">(\d+)\.</span><div>)<b>(.+?)</b>',
                            lambda m: m[1] + link(where["100선 "][int(m[2])][0], m[3], f"q{m[2]}"), pages["items"])
    need(pages["items"].count("open=sum/") >= 100, "100선 목차의 문항 링크")
    need(pages["start"].count('href="eia:d=') == len(start["days"]), "시작 기준의 날짜 링크")
    lines = {k: where_line(v.read(v.one(f"40-법령요약/{f}"))) for k, (_, _, f) in LAWS.items()}
    pages["cards"], n = re.subn(r"항목 끝 <span class=\"src\">\[법 L12\]</span> = 요약본 줄 번호\([^)]*\)", "항목 끝의 작은 글씨 = 근거 조문(누르면 법령 정리의 그 조문이 열림, 영 = 시행령, 규칙 = 시행규칙)", pages["cards"])
    need(n == 1, "카드의 근거 표시 설명")
    for name in pages.keys() - {"sheet"}:
        pages[name] = cite_articles(pages[name], lines)
        pages[name] = pages[name].replace("「모의」", "「자체 제작 문제」")
    need(not any(re.search(r"\[(?:법|령|규|별|규별) L\d", p) for p in pages.values()), "줄 번호로 남은 근거")
    articles: list[dict] = []
    for name in ("act", "decree", "rule"):
        pages[name], found = mark_articles(pages[name], name)
        articles += found
        pages[name] = article_nav(pages[name], found)
    # 칸이나 항목에 혼자 선 링크는 폰에서 누를 자리를 넓힌다(글 속 링크는 줄 간격을 지킨다)
    for name in pages.keys() - {"sheet"}:
        pages[name] = re.sub(r'(<t[dh][^>]*>|<p>|<li[^>]*>(?:<span[^>]*>[^<]*</span><div>)?)<a class="r"([^>]*>[^<]*</a>)(?=</t[dh]>|</p>|</li>|</div></li>)',
                             r'\1<a class="r solo"\2', pages[name])
    # 긴 문서는 장마다 묶어, 화면 밖의 장은 다가갈 때 그리게 한다(DOC_CSS 의 .part)
    for name, page in pages.items():
        if name != "sheet":
            page = line_breaks(page)
        long = name != "sheet" and len(re.findall(r"<[a-z]", page)) > 1500
        (docs / f"{name}.html").write_text(split_parts(page) if long else page, encoding="utf-8")
    refs = [*start["prep"], *start["days"]]
    need(all(n in extra for m in maps for r in m["rows"] for n in r["extra"]), "지도의 보강 분야 번호")
    for r in (r for m in maps for r in m["rows"]):
        r["see"] = read_see(r["see"], extra)
        r["topic"] = f"{r['scope']}(기출 수 미집계)" if r["topic"] == "집계 없음" else r["topic"].replace("(집계 없음)", "(기출 수 미집계)")
    need(all(k in laws for x in [refs, *(m["rows"] for m in maps)] for r in x for k in r["laws"]), "법령 요약 기호")
    need(all(c in cards and f'id="c{c}"' in pages["cards"] for c in range(1, 21)), "카드 위치")
    need(all(n in items for r in refs for n in r["items"]) and all(n in cards for r in refs for n in r["cards"])
         and all(n in extra and f'id="s{n}"' in pages["extra"] for r in refs for n in r["extra"]), "시작 기준의 자료 번호")
    left = sorted(set(items) - {n for d in start["days"] for n in d["items"]}), sorted(set(cards) - {n for d in start["days"] for n in d["cards"]})
    if left[0] or left[1]:
        print(f"참고: 날짜별 표에 없는 자료 — 100선 {left[0]}, 카드 {left[1]}")

    need(len(plan["phases"]) == 6 and [p["no"] for p in plan["phases"]] == list(range(6)), "단계 6개")
    need(sum(p["hours"] for p in plan["phases"]) == plan["span"]["hours"], "단계별 시간 합계")
    need([w["no"] for w in weeks] == list(range(1, len(weeks) + 1)) and len(weeks) == 36, "36주")
    need(len(sheet) == 5, "실행지 5일")
    need(len(maps) == 4 and [m["period"] for m in maps] == [1, 2, 3, 4], "과목 지도 4장")
    need(len(cards) == 20, "카드 20장")
    need(all(c in cards for m in maps for r in m["rows"] for c in r["cards"]), "지도의 카드 번호")

    data = {
        "builtAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "plan": plan, "weeks": weeks, "sheet": sheet, "reviews": reviews(sheet), "reviewSteps": REVIEW_STEPS,
        "scoring": parse_scoring(v.read(answer_p)),
        "maps": maps, "items": list(items.values()), "cards": [{"no": n, "title": t} for n, t in cards.items()],
        "episodes": episodes, "checks": checks, "start": start, "extra": [{"no": n, "title": t} for n, t in extra.items()], "laws": laws, "articles": articles,
        "topics": topics, "topicBook": "topics" in pages,
    }
    found_in = [r for n, p in pages.items() if not NO_FIND.match(n) for r in find_rows(f"doc/{n}", p)]
    for e in episodes:
        if e["summary"]:
            found_in += find_rows(f"sum/{e['ep']}", (sums / f"{e['ep']}.html").read_text(encoding="utf-8"))
    need(len(found_in) > 300 and any("스코핑" in r["text"] for r in found_in), "본문 찾기 자료")
    (out / "find.json").write_text(json.dumps(found_in, ensure_ascii=False), encoding="utf-8")
    (out / "find.json").chmod(0o600)
    target = out / "study.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    target.chmod(0o600)
    gaps = sum(bool(r["gap"]) for m in maps for r in m["rows"])
    print(f"완료 {target}\n단계 {len(plan['phases'])} · 주차 {len(weeks)} · 모의·점검 {len(plan['events'])} · 법령 {len(plan['laws'])} · "
          f"실행지 {len(sheet)}일 · 복습 {len(data['reviews'])} · 지도 {len(maps)}장 {sum(len(m['rows']) for m in maps)}행(보강 {gaps}) · "
          f"100선 {len(items)} · 카드 {len(cards)} · 주제 카드 {len(topics)} · 요약서 {sum(e['summary'] for e in episodes)} · 문서 {len(pages)} · 조문 {len(articles)} · 시작 기준 {len(start['days'])}일 · 음원 {sum(bool(e['audio']) for e in episodes)}")
    if a.upload:
        upload(out, a.env)


if __name__ == "__main__":
    main()
