#!/usr/bin/env python3
"""학습 노트(마크다운) → '환평준비' 탭 표시용 JSON 사본 생성. 원본은 읽기만 한다.

이 저장소는 공개라서 학습 자료·일정은 여기에 두지 않는다. 결과는 저장소 밖
(기본 ~/.asuradb-eia)에 쓰고, 개발 서버(vite.config.ts 의 eiaStudyDev)가 그 폴더를 읽는다.

    EIA_VAULT="<노트 폴더>" python3 scripts/build_eia_study.py [--out DIR] [--upload] [--audio]

--upload 는 결과를 비공개 버킷 eia-study 에 올린다(배포본이 읽는 곳). 접속 정보는 환경변수나
--env 로 지정한 .env 의 SUPABASE_URL · SUPABASE_SERVICE_KEY 를 쓴다.
음원은 크고 거의 바뀌지 않으므로 --upload 에 --audio 를 같이 줄 때만 올린다.

원본 형식이 바뀌어 건수가 어긋나면 결과를 쓰지 않고 중단한다.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

WEEKDAYS = "월화수목금토일"
REVIEW_STEPS = (1, 7, 21)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def need(ok: object, msg: str) -> None:
    if not ok:
        sys.exit(f"중단: {msg}")


KINDS = {".json": "application/json; charset=utf-8", ".html": "text/html; charset=utf-8", ".pdf": "application/pdf", ".mp3": "audio/mpeg"}


def upload(out: Path, env: Path | None, audio: bool) -> None:
    """study.json 과 요약서·문서를 비공개 버킷에 덮어쓴다. study.json 은 마지막에 올려 목록이 파일보다 앞서지 않게 한다."""
    text = env.expanduser().read_text(encoding="utf-8") if env else ""

    def cred(k: str) -> str:
        m = re.search(rf"^{k}=(.+)$", text, re.M)
        return os.environ.get(k) or (m[1].strip().strip("\"'") if m else "")

    base, key = cred("SUPABASE_URL").rstrip("/"), cred("SUPABASE_SERVICE_KEY")
    need(base.startswith("https://") and key, "SUPABASE_URL · SUPABASE_SERVICE_KEY 필요(--env)")
    files = [*(sorted((out / "audio").glob("ep??.mp3")) if audio else []), *sorted((out / "sum").glob("ep??.html")),
             *sorted((out / "doc").glob("*.html")), *sorted((out / "pdf").glob("*.pdf")), out / "study.json"]
    for f in files:
        req = urllib.request.Request(
            f"{base}/storage/v1/object/eia-study/{f.relative_to(out).as_posix()}", data=f.read_bytes(), method="POST",
            headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": KINDS[f.suffix],
                     "Cache-Control": "no-cache", "x-upsert": "true"})
        with urllib.request.urlopen(req, timeout=300 if f.suffix == ".mp3" else 60) as r:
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
            cells = [c.strip() for c in re.sub(r"^\|{2,}", "|", line.strip()).strip("|").split("|")]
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
        return nfc(p.read_text(encoding="utf-8"))


# ── 계획 ──────────────────────────────────────────────────────────────────

def full_date(mmdd: str, start: date) -> str:
    """'01-04' 처럼 연도가 빠진 날짜에 연도를 채운다(계획 시작일 이후 첫 날짜)."""
    m, d = map(int, mmdd.split("-"))
    y = start.year if (m, d) >= (start.month, start.day) else start.year + 1
    return date(y, m, d).isoformat()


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
    url = re.search(r"\]\((https://www\.keiti\.re\.kr/[^)]+)\)", text)

    return {
        "exam": {"round": exam[1], "date": exam[2], "rows": exam_rows, "notes": notes, "url": url and url[1]},
        "span": {"from": m[1], "to": m[2], "days": int(m[3]), "hours": int(m[4])},
        "phases": phases, "events": events, "laws": laws, "audio": audio,
        "daily": blocks, "weekdays": list(wd.groups()),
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
        "subject": title.split(" — ")[0], "steps": steps, "warm": plain(warm[1]), "talk": plain(talk[1]),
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


def parse_chapters(text: str, items: list[int]) -> list[dict]:
    """음원 구간표('04:00  2. …') → 문항 번호와 시작 초. 구간 순서는 그 편의 문항 순서와 같다."""
    at = [int(m) * 60 + int(s) for m, s in re.findall(r"^(\d+):(\d\d)  \d+\. ", text, re.M)]
    need(len(at) == len(items) and at == sorted(at), "음원 구간표")
    return [{"no": n, "at": t} for n, t in zip(items, at)]


def script_text(text: str, items: list[dict]) -> str:
    """대본의 '○ 번째 문제입니다' 앞에 문항 제목을 넣어 목차와 위치를 만든다."""
    rest = iter(items)
    out = []
    for line in text.splitlines():
        if re.match(r"진행자: .{0,16}번째 문제", line):
            i = next(rest, None)
            need(i, "대본의 문항 수")
            out += [f"## {i['no']}. {i['title']}", ""]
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
    days = [{"date": r[0], "subject": plain(r[1]), **parse_refs(r[2])} for r in table(text, "날짜", "과목")["rows"]]
    need(prep and days, "시작 기준 표")
    for d in days:
        need(date.fromisoformat(d["date"]).weekday() < 5, f"시작 기준의 주말 날짜 ({d['date']})")
        need(d["items"] or d["cards"] or d["extra"], f"시작 기준의 자료 ({d['date']})")
    need([d["date"] for d in days] == sorted({d["date"] for d in days}), "시작 기준의 날짜 순서·중복")
    return {"prep": prep, "days": days}


# ── 문서: 노트를 브라우저에서 바로 읽는 HTML 로 ─────────────────────────────

DOC_CSS = """
*{box-sizing:border-box}html{background:#eef2ef;scroll-behavior:auto}
body{max-width:860px;margin:24px auto;padding:28px 34px;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.12);color:#222;
font:15px/1.65 "Noto Sans KR","Apple SD Gothic Neo",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
h1{color:#174332;font-size:24px;line-height:1.35;margin:0 0 12px}
h2{background:#174332;color:#fff;font-size:18px;line-height:1.45;margin:28px 0 10px;padding:7px 14px;scroll-margin-top:8px}
h3{color:#174332;font-size:18px;line-height:1.45;margin:24px 0 8px}h4,h5{color:#174332;font-size:16px;line-height:1.5;margin:18px 0 6px}h5{font-size:15px}b{color:#174332}mark{background:none;color:inherit;font-weight:700;text-decoration:underline;text-underline-offset:3px}a{color:#174332}
ul,ol{margin:4px 0 8px;padding-left:22px}li{margin:3px 0}li ul,li ol{margin:2px 0 6px}
ol:has(>li.n),ul:has(>li.n){display:grid;grid-template-columns:max-content minmax(0,1fr);column-gap:.45em;padding-left:4px}
:has(>li.n)>li:not(.n){grid-column:2}li.n{display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:baseline}
li.w{list-style:none;text-indent:-1.3em}:has(>li.n)>li.w:not(.n){grid-column:1/-1;padding-left:1.3em}li.w>ul,li.w>ol,li.w a.r{text-indent:0}
h4.o{display:flex;column-gap:.3em;margin:18px 0 6px;font-size:17px;line-height:1.5;color:#174332}h4.o span{flex:none;min-width:1.5em}div.o{margin-left:22px}
:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n,div.o>ol>li.n{margin-top:8px}
:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n>.d,:is(ol,ul):has(>li.n>div>:is(ol,ul))>li.n>div>.h,div.o>ol>li.n>.d,div.o>ol>li.n>div>.h{font-size:16px;font-weight:700}
blockquote{margin:8px 0;padding:8px 14px;background:#eef2ef;border-left:4px solid #174332}
.t{overflow-x:auto;margin:6px 0 12px}table{width:100%;border-collapse:collapse;font-size:14px}
th,td{border:1px solid #d5dcd7;padding:6px 9px;vertical-align:top;text-align:left;overflow-wrap:break-word}.k{white-space:nowrap}th{background:#f4f6f4;color:#174332}
code{background:#eef2ef;padding:1px 4px}pre{background:#eef2ef;padding:10px 14px;overflow-x:auto}hr{border:0;border-top:1px solid #d5dcd7;margin:20px 0}
.src{color:#6b756f;font-size:12px}
.ask{margin:12px 0 14px;padding:11px 15px;border:1px solid #9fb5a8;border-radius:8px;background:#eef2ef}.ask b{display:block;font-size:12px}.ask p{margin:2px 0 0;font-weight:600}.ask .src{font-weight:400}
nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:14px 0 8px}
nav a{display:block;padding:11px 13px;border:1px solid #cbd6cf;border-radius:8px;background:#fff;text-decoration:none;font-size:14px;line-height:1.5;color:#222;break-inside:avoid}
nav a:hover{background:#eef2ef;border-color:#174332}nav a:focus-visible{outline:2px solid #174332;outline-offset:2px}
nav i{display:block;font-style:normal;font-size:12px;font-weight:700;color:#4a6b5b}nav b{display:block}nav small{display:block;margin-top:3px;font-size:12px;color:#5b665f}
a.r{display:inline-block;padding:2px 5px;border-radius:4px;font-weight:600;text-underline-offset:3px}a.r:hover,a.r:focus-visible{background:#dfe9e3}
li.n>div>a.r:first-child{display:inline;margin-left:-5px}
@media(max-width:640px){div.o{margin-left:10px}a.r{padding:5px 7px}li.n>div>a.r:first-child{margin-left:-7px}body{margin:0;padding:18px 16px}nav{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}nav a{padding:10px 11px}}
@media print{html{background:#fff}body{margin:0;padding:0;box-shadow:none;max-width:none}}
"""


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s.replace("==노란 강조==", "==밑줄 강조=="))  # 화면의 강조는 밑줄(DOC_CSS)
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", lambda m: m[1].split("/")[-1], s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s\"]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    # 답안 뼈대 카드의 근거 표시([법 L12]) 는 옅게
    return re.sub(r"(\[(?:법|령|규|별|규별) L[^\]]+\])", r'<span class="src">\1</span>', s)


# 항목 글이 스스로 번호로 시작하는 경우. 날짜(2026. 9. 1.)와 수치(25점 …)는 뺀다
NUMBERED = re.compile(
    r"\**(?:[①-⑳㉑-㉟⑴-⒇]"  # ①
    r"|(?:\((?:\d{1,2}|[가-하])\)|\d{1,2}(?:-[가-하\d])?[.)]|[가-하][.)]|[A-Z][.)])\s+(?!\d+\.)"  # 1. 1) (1) 2-가) 가. A.
    r"|(?:제\d+[조항호](?:의\d+)?|\d{1,3}호(?:의\d+)?|[가-하]목)(?:제\d+[항호](?:의\d+)?|[·~]?[가-하]목)*(?=[\s(]|$))"  # 제9조제1항 · 1호 · 가목
)


# 그중 번호를 따로 한 칸에 두고 글을 내어쓰는 것. 조문(제9조제1항 …)은 번호가 아니라 글의 일부라서 뺀다
MARKER = re.compile(r"(\**)((?:[①-⑳㉑-㉟⑴-⒇]'?|\((?:\d{1,2}|[가-하])\)|\d{1,3}(?:-[가-하\d])?[.)]|[가-하A-Z][.)]|제?\d{1,3}호(?:의\d+)?(?=\s))(?:\s+:(?=\s))?)\s*(.+)")


# 개요 번호: 'Ⅰ. 제목' 은 아래 내용을 한 단계 들이고, '1. 제목 : …' 은 제목까지만 굵게 한다(굵기는 하위 항목이 있는 목록에만, DOC_CSS)
ROMAN = re.compile(r"([Ⅰ-Ⅻ]\.) (.+)")
HEAD = re.compile(r"([^*`\[:→]{1,30}?)((?: :| →)(?: .*)?)")


NAV = r"((?:카드 )?\d+(?=\.)|제\d+장(?:의\d+)?|\[별표 [\d의]+\])\.? *(.+)"


# 글이 긴 칸 안의 날짜(2000-01-01~01-03)는 붙임표에서 줄을 바꾸지 않는다
DATE = re.compile(r"(?<![\w/-])(?:\d{4}-)?\d\d-\d\d(?![\w/-])")
KEEP = r'<span class="k">\g<0></span>'


def columns(head: list[str], rows: list[list[str]]) -> tuple[list[str], int]:
    """표 칸의 표시: 날짜·구분처럼 짧은 칸은 줄을 바꾸지 않고, 칸이 많으면 좁은 화면에서 옆으로 밀어 보게 한다."""
    need(all(len(r) == len(head) for r in rows), f"표 칸 수 ({head[0]})")
    size = [max(len(plain(c)) for c in col) for col in zip(head, *rows)]
    room = 110 if len(head) > 4 else 80
    return [' class="k"' if n <= 10 else "" for n in size], sum(min(n * 14 + 20, 160 if n <= 10 else room) for n in size)


def nav_card(href: str, label: str) -> str:
    """목차의 박스 카드 하나: 번호 / 제목 / 끝 괄호나 '—' 뒤의 덧붙임."""
    no, name = re.fullmatch(NAV, label).groups()
    name = name.replace("·", "&#8288;·")  # 가운뎃점이 줄 맨 앞에 오지 않게
    m = re.fullmatch(r"(.+?)(?:\(([^()]+)\)| — (.+))", name)
    sub = f"<small>{m[2] or m[3]}</small>" if m else ""
    return f'<a href="{href}"><i>{no}</i><b>{m[1] if m else name}</b>{sub}</a>'


def to_html(text: str, anchor: str | None = None, prefix: str = "", nav: bool = False) -> str:
    """이 노트들이 쓰는 문법(제목·중첩 목록·표·인용·코드·문단)만 바꾼다.

    anchor 는 제목(##)에서 번호를 잡는 정규식이고, 그 제목에 id=prefix+번호 를 단다."""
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
                body.append(f"<pre>{html.escape(chr(10).join(code))}</pre>")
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
            css, width = columns(t[0]["head"], t[0]["rows"])
            rows = "".join("<tr>" + "".join(f"<td{k}>{inline(c) if k else DATE.sub(KEEP, inline(c))}</td>" for c, k in zip(r, css)) + "</tr>" for r in t[0]["rows"])
            body.append(f'<div class="t"><table style="min-width:{width}px"><thead><tr>' + "".join(f"<th{k}>{inline(c)}</th>" for c, k in zip(t[0]["head"], css))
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
            item = li[3] if li[2] in "-*" else f"{li[2]} {li[3]}"
            m = MARKER.fullmatch(item) if li[2] not in "-*" or NUMBERED.match(item) else None
            if m:
                no, rest = f"<b>{m[2]}</b>" if m[1] else m[2], inline(m[1] + m[3])
                top = re.fullmatch(r"\d+\.", m[2])
                mark = ' class="d"' if top else ""
                head = HEAD.fullmatch(m[3]) if top and not m[1] else None
                if head:
                    rest = f'<span class="h">{inline(head[1])}</span>{inline(head[2])}'
                elif top and re.match(rf" {{{depth + 1},}}([-*]|\d+[.)]) ", lines[i + 1]):
                    rest = f'<span class="h">{rest}</span>'
                body.append(f'<li class="n"><span{mark}>{no}</span><div>{rest}')
            else:
                body.append(f"<li{' class="w"' if NUMBERED.match(item) else ''}>{inline(item)}")
            ends.append("</div></li>" if m else "</li>")
        elif h:
            leave()
            lv, label, attr = len(h[1]), inline(h[2]), ""
            if lv == 1 and not title:
                title = plain(h[2])
            n = re.match(anchor, h[2]) if anchor and lv == 2 else None
            if n:
                attr = f' id="{prefix}{n[1]}"'
                if nav:
                    links.append(nav_card(f"#{prefix}{n[1]}", label))
            body.append(f"<h{lv}{attr}>{label}</h{lv}>")
            if lv == 1 and nav:
                body.append("<!--nav-->")
        elif line.startswith("```"):
            leave()
            code = []
        elif line.startswith(">"):
            leave()
            body.append(f"<blockquote>{inline(line[1:].strip())}</blockquote>")
        elif re.fullmatch(r"-{3,}", line):
            leave()
            body.append("<hr>")
        elif line.strip():
            leave()
            body.append(f"<p>{inline(line.strip())}</p>")
    leave()
    need(title and code is None, "문서 제목 또는 코드 묶음")
    page = "".join(body).replace("</blockquote><blockquote>", "<br>").replace("<!--nav-->", f"<nav>{''.join(links)}</nav>")
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{DOC_CSS}</style></head><body>{page}</body></html>")


def link(target: str, label: str, at: str = "", tip: str = "") -> str:
    """다른 자료로 가는 링크. 'eia:' 는 탭(src/lib/eiaStudy.ts)이 문서를 열 때 탭 주소로 바꾼다."""
    at = f"&amp;at={at}" if at else ""
    tip = f' title="{html.escape(tip)}"' if tip else ""
    return f'<a class="r" href="eia:{target}{at}" target="_blank" rel="noopener"{tip}>{label}</a>'


# 다른 문서를 가리키는 이름. 앞은 글 속 어디서나, 뒤는 표 칸 전체가 그 이름일 때만 링크로 바꾼다
NAMES = {"학습계획 v4": "plan", "핵심카드 20장": "cards", "보강 5개 분야 핵심자료": "extra", "제1~28회_필기_출제지도": "exams",
         "환평_2주차_4과목_진단_문제지": "diag", "환평_2주차_4과목_진단_채점표": "diagkey", "100선_목차": "items",
         "05_환경영향평가_답안뼈대카드": "cards", "환평_보강5개분야_핵심학습자료": "extra"}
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
            return m[1] + re.sub(r"\d+", lambda n: one(m[1], n[0]), m[2])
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


CHAPTER = r"제(\d+(?=장(?!의))|\d+장의\d+)"
TABLE = r"\[별표 ([\d의]+)\]"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=os.environ.get("EIA_VAULT"))
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--audio", action="store_true", help="--upload 때 음원도 올린다")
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

    plan, weeks, sheet = parse_plan(v.read(plan_p)), parse_weeks(v.read(weeks_p)), parse_sheet(v.read(sheet_p))
    items, eps = parse_items(v.read(items_p))
    cards = {int(n): plain(t) for n, t in re.findall(r"^## 카드 (\d+)\. (.+)$", v.read(cards_p), re.M)}
    maps = sorted((parse_map(v.read(p)) for p in map_ps), key=lambda x: x["period"])
    start = parse_start(v.read(start_p))

    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    sums = out / "sum"
    shutil.rmtree(sums, ignore_errors=True)
    sums.mkdir()
    sounds = out / "audio"
    sounds.mkdir(exist_ok=True)
    episodes, scripts = [], {}
    for ep, name in sorted(eps.items()):
        tag = f"ep{ep:02d}"
        summary = v.glob(f"00-Inbox/환평_읽기자료_PDF/SUM_환평_{tag}_요약서.html")
        if summary:
            # 사본에만 문항 위치(id=q번호)를 달아 탭에서 그 문항으로 바로 열리게 한다
            page = re.sub(r"<h2(?=><span class=\"?h2t\"?>제(\d+)문)", r'<h2 id="q\1" style="scroll-margin-top:8px"', v.read(summary[0]))
            missing = [i["no"] for i in items.values() if i["ep"] == ep and f'id="q{i["no"]}"' not in page]
            need(not missing, f"{tag} 요약서에 없는 문항 {missing}")
            (sums / f"{tag}.html").write_text(page, encoding="utf-8")
        # 이름순에서 'ep02-typecast.mp3' 가 '-날짜-r2' 뒤로 가므로 날짜판을 먼저 찾는다
        mp3 = v.glob(f"70-음원/{tag}-typecast-*.mp3") or v.glob(f"70-음원/{tag}-typecast.mp3")
        mine = [i for i in items.values() if i["ep"] == ep]
        chapters = None
        if mp3:
            src, dst = mp3[-1], sounds / f"{tag}.mp3"
            if not dst.exists() or (dst.stat().st_size, int(dst.stat().st_mtime)) != (src.stat().st_size, int(src.stat().st_mtime)):
                shutil.copy2(src, dst)
            chapters = parse_chapters(v.read(src.with_name(src.stem + "-chapters.txt")), [i["no"] for i in mine])
        script = v.glob(f"60-대본/{tag}.md")
        if script:
            scripts[f"script{ep:02d}"] = to_html(script_text(v.read(script[0]), mine), r"(\d+)\.", "q", nav=True)
        episodes.append({"ep": tag, "name": name, "summary": bool(summary), "script": bool(script), "chapters": chapters,
                         "date": next((x["date"] for x in plan["audio"] if x["ep"] == tag), None), "items": [i["no"] for i in mine]})

    law_ps = {re.search(r"보강([A-Z]\d?)", nfc(p.name))[1]: p for p in v.glob("40-법령요약/*보강*.md")}
    docs = out / "doc"
    shutil.rmtree(docs, ignore_errors=True)
    docs.mkdir()
    pages = {
        "start": to_html(v.read(start_p)), "answer": to_html(v.read(answer_p)), "plan": to_html(v.read(plan_p)),
        "cards": to_html(v.read(cards_p), r"카드 (\d+)\.", "c", nav=True),
        "extra": to_html(v.read(extra_p), r"(\d+)\.", "s", nav=True),
        "items": to_html(v.read(items_p)), "exams": to_html(v.read(exams_p)), "sheet": v.read(print_p),
        **{f"law{k}": to_html(v.read(p)) for k, p in law_ps.items()},
        # 법령 정리: 장·별표로 가는 목차를 붙인다
        "act": to_html(v.read(v.one("40-법령요약/01_환경영향평가법.md")), CHAPTER, "ch", nav=True),
        "decree": to_html(v.read(v.one("40-법령요약/02_환경영향평가법_시행령.md")), CHAPTER, "ch", nav=True),
        "rule": to_html(v.read(v.one("40-법령요약/03_환경영향평가법_시행규칙.md"))),
        "decreetable": to_html(v.read(v.one("40-법령요약/04_환경영향평가법_시행령_별표.md")), TABLE, "t", nav=True),
        "ruletable": to_html(v.read(v.one("40-법령요약/06_환경영향평가법_시행규칙_별표.md")), TABLE, "t", nav=True),
        "compare": to_html(v.read(v.one("10-개념/환경영향평가제도/3종_평가_한눈비교.md"))),
        "diag": to_html(v.read(v.one("30-답안틀/환평_2주차_4과목_진단_문제지.md"))),
        "diagkey": to_html(v.read(v.one("30-답안틀/환평_2주차_4과목_진단_채점표.md"))),
        "trend": to_html(v.read(v.one("80-참고/*기출_빈도분석_*.md"))),
        "weeks": to_html(v.read(weeks_p)), "ledger": to_html(v.read(v.one("90-일지/환평_일일진도원장.md"))),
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
    pdfs = out / "pdf"
    pdfs.mkdir(exist_ok=True)
    shutil.copy2(v.one("00-Inbox/환평_읽기자료_PDF/Q6_3과목_보완모의_6문제.pdf"), pdfs / "mock.pdf")
    laws = {k: re.search(r"<title>(.+?)</title>", pages[f"law{k}"])[1] for k in law_ps}
    extra = {int(n): plain(t) for n, t in re.findall(r'^## (\d+)\. (.+?)(?: — .+)?$', v.read(extra_p), re.M)}
    where = {
        "100선 ": {n: (f"open=sum/ep{i['ep']:02d}", f"q{n}", i["title"]) for n, i in items.items()},
        "카드 ": {n: ("open=doc/cards", f"c{n}", t) for n, t in cards.items()},
        "보강5 §": {n: ("open=doc/extra", f"s{n}", t) for n, t in extra.items()},
    }
    for name in pages.keys() - {"sheet"}:        # 실행지는 인쇄용 원본 그대로
        pages[name] = link_refs(pages[name], name, where)
    # 시작 기준의 날짜 → 그날의 '오늘' 화면, 100선 목차의 제목 → 그 문항
    pages["start"] = re.sub(r"(<td[^>]*>)(\d{4}-\d\d-\d\d)(?=</td>)", lambda m: m[1] + link(f"d={m[2]}", m[2]), pages["start"])
    pages["items"] = re.sub(r'(<li class="n"><span class="d">(\d+)\.</span><div>)<b>(.+?)</b>',
                            lambda m: m[1] + link(where["100선 "][int(m[2])][0], m[3], f"q{m[2]}"), pages["items"])
    need(pages["items"].count("open=sum/") >= 100, "100선 목차의 문항 링크")
    need(pages["start"].count('href="eia:d=') == len(start["days"]), "시작 기준의 날짜 링크")
    for name, page in pages.items():
        (docs / f"{name}.html").write_text(page, encoding="utf-8")
    refs = [*start["prep"], *start["days"]]
    need(all(n in extra for m in maps for r in m["rows"] for n in r["extra"]), "지도의 보강 분야 번호")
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
        "maps": maps, "items": list(items.values()), "cards": [{"no": n, "title": t} for n, t in cards.items()],
        "episodes": episodes, "checks": checks, "start": start, "extra": [{"no": n, "title": t} for n, t in extra.items()], "laws": laws,
    }
    target = out / "study.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    target.chmod(0o600)
    gaps = sum(bool(r["gap"]) for m in maps for r in m["rows"])
    print(f"완료 {target}\n단계 {len(plan['phases'])} · 주차 {len(weeks)} · 모의·점검 {len(plan['events'])} · 법령 {len(plan['laws'])} · "
          f"실행지 {len(sheet)}일 · 복습 {len(data['reviews'])} · 지도 {len(maps)}장 {sum(len(m['rows']) for m in maps)}행(보강 {gaps}) · "
          f"100선 {len(items)} · 카드 {len(cards)} · 요약서 {sum(e['summary'] for e in episodes)} · 문서 {len(pages)} · 시작 기준 {len(start['days'])}일 · 음원 {sum(bool(e['chapters']) for e in episodes)}")
    if a.upload:
        upload(out, a.env, a.audio)


if __name__ == "__main__":
    main()
