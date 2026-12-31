#!/usr/bin/env python3
"""학습 노트(마크다운) → '환평준비' 탭 표시용 JSON 사본 생성. 원본은 읽기만 한다.

이 저장소는 공개라서 학습 자료·일정은 여기에 두지 않는다. 결과는 저장소 밖
(기본 ~/.asuradb-eia)에 쓰고, 개발 서버(vite.config.ts 의 eiaStudyDev)가 그 폴더를 읽는다.

    EIA_VAULT="<노트 폴더>" python3 scripts/build_eia_study.py [--out DIR] [--upload]

--upload 는 결과를 비공개 버킷 eia-study 에 올린다(배포본이 읽는 곳). 접속 정보는 환경변수나
--env 로 지정한 .env 의 SUPABASE_URL · SUPABASE_SERVICE_KEY 를 쓴다.

원본 형식이 바뀌어 건수가 어긋나면 결과를 쓰지 않고 중단한다.
"""
from __future__ import annotations

import argparse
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


def upload(out: Path, env: Path | None) -> None:
    """study.json 과 요약서를 비공개 버킷에 덮어쓴다. study.json 은 마지막에 올려 목록이 파일보다 앞서지 않게 한다."""
    text = env.expanduser().read_text(encoding="utf-8") if env else ""

    def cred(k: str) -> str:
        m = re.search(rf"^{k}=(.+)$", text, re.M)
        return os.environ.get(k) or (m[1].strip().strip("\"'") if m else "")

    base, key = cred("SUPABASE_URL").rstrip("/"), cred("SUPABASE_SERVICE_KEY")
    need(base.startswith("https://") and key, "SUPABASE_URL · SUPABASE_SERVICE_KEY 필요(--env)")
    files = [*sorted((out / "sum").glob("ep??.html")), out / "study.json"]
    for f in files:
        kind = "application/json" if f.suffix == ".json" else "text/html"
        req = urllib.request.Request(
            f"{base}/storage/v1/object/eia-study/{f.relative_to(out).as_posix()}", data=f.read_bytes(), method="POST",
            headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": f"{kind}; charset=utf-8",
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

    def rel(self, p: Path) -> str:
        return nfc(str(p.relative_to(self.root)))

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
            "gap": "" if r[3] == "–" else plain(r[3]), "blank": see == "공백",
        })
    return {"subject": title[1], "period": int(head[1]), "time": head[2], "center": head[3], "first": plain(first[1]), "rows": rows}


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
    exams_p = v.one("80-참고/*필기_출제지도.md")
    map_ps = [p for d in sorted((v.root / "10-개념").iterdir()) if d.is_dir() for p in d.iterdir() if nfc(p.name) == "00_과목지도.md"]

    plan, weeks, sheet = parse_plan(v.read(plan_p)), parse_weeks(v.read(weeks_p)), parse_sheet(v.read(sheet_p))
    items, eps = parse_items(v.read(items_p))
    cards = {int(n): plain(t) for n, t in re.findall(r"^## 카드 (\d+)\. (.+)$", v.read(cards_p), re.M)}
    maps = sorted(({**parse_map(v.read(p)), "path": v.rel(p)} for p in map_ps), key=lambda x: x["period"])

    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    sums = out / "sum"
    shutil.rmtree(sums, ignore_errors=True)
    sums.mkdir()
    episodes = []
    for ep, name in sorted(eps.items()):
        tag = f"ep{ep:02d}"
        summary = v.glob(f"00-Inbox/환평_읽기자료_PDF/SUM_환평_{tag}_요약서.html")
        if summary:
            shutil.copyfile(summary[0], sums / f"{tag}.html")
        # 이름순에서 'ep02-typecast.mp3' 가 '-날짜-r2' 뒤로 가므로 날짜판을 먼저 찾는다
        mp3 = v.glob(f"70-음원/{tag}-typecast-*.mp3") or v.glob(f"70-음원/{tag}-typecast.mp3")
        episodes.append({"ep": tag, "name": name, "summary": bool(summary), "audio": v.rel(mp3[-1]) if mp3 else None,
                         "date": next((x["date"] for x in plan["audio"] if x["ep"] == tag), None),
                         "items": [i["no"] for i in items.values() if i["ep"] == ep]})

    need(len(plan["phases"]) == 6 and [p["no"] for p in plan["phases"]] == list(range(6)), "단계 6개")
    need(sum(p["hours"] for p in plan["phases"]) == plan["span"]["hours"], "단계별 시간 합계")
    need([w["no"] for w in weeks] == list(range(1, len(weeks) + 1)) and len(weeks) == 36, "36주")
    need(len(sheet) == 5, "실행지 5일")
    need(len(maps) == 4 and [m["period"] for m in maps] == [1, 2, 3, 4], "과목 지도 4장")
    need(len(cards) == 20, "카드 20장")
    need(all(c in cards for m in maps for r in m["rows"] for c in r["cards"]), "지도의 카드 번호")

    data = {
        "builtAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "vault": nfc(v.root.name),
        "paths": {"plan": v.rel(plan_p), "weeks": v.rel(weeks_p), "sheet": v.rel(sheet_p), "items": v.rel(items_p),
                  "cards": v.rel(cards_p), "extra": v.rel(extra_p), "exams": v.rel(exams_p)},
        "plan": plan, "weeks": weeks, "sheet": sheet, "reviews": reviews(sheet), "reviewSteps": REVIEW_STEPS,
        "maps": maps, "items": list(items.values()), "cards": [{"no": n, "title": t} for n, t in cards.items()],
        "episodes": episodes,
    }
    target = out / "study.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    target.chmod(0o600)
    gaps = sum(bool(r["gap"]) for m in maps for r in m["rows"])
    print(f"완료 {target}\n단계 {len(plan['phases'])} · 주차 {len(weeks)} · 모의·점검 {len(plan['events'])} · 법령 {len(plan['laws'])} · "
          f"실행지 {len(sheet)}일 · 복습 {len(data['reviews'])} · 지도 {len(maps)}장 {sum(len(m['rows']) for m in maps)}행(보강 {gaps}) · "
          f"100선 {len(items)} · 카드 {len(cards)} · 요약서 {sum(e['summary'] for e in episodes)} · 음원 {sum(bool(e['audio']) for e in episodes)}")
    if a.upload:
        upload(out, a.env)


if __name__ == "__main__":
    main()
