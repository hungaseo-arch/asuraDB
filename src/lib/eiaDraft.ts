import { addDays, daysBetween } from '@/lib/eiaStudy';

/**
 * 날짜마다 하나씩 두는 진행·기록 초안. 이 기기의 브라우저에만 남는다(원장 기록은 봇이 맡는다).
 * 분과 점수는 문제 코드('실-단')나 '모의-정책' 으로 나눠 두어, 금요일에 과목을 바꿔도 앞서 적은 값이 지워지지 않는다.
 */
export interface Draft {
  mode: 60 | 240 | null;
  picked: string[];
  /** 끝낸 단계 */
  done: string[];
  /** 금요일에 다른 과목으로 바꾸기 전까지 끝낸 단계 — 그 과목을 다시 고르면 돌아온다 */
  doneOf: Record<string, string[]>;
  did: string; /** null = 아직 손대지 않아 끝낸 단계의 합계를 쓴다 */ total: string | null; audio: string; stuck: string; recall: string;
  mins: Record<string, string>;
  scores: Record<string, string>;
  /** 채점표 칸 — '실-단:0' */
  marks: Record<string, string>;
  /** 쓴 문항 — 단답·논술마다 100선 번호(목록에서 고름)나 적은 글 */
  chosen: Record<string, string>;
  /** 마지막으로 복사한 문안 */
  copied: string;
  /** 그 문안이 봇 점검 시각 뒤에 복사한 정정 요청인지 */
  copiedLate: boolean;
  /** 봇 점검 시각 전에 마지막으로 복사한 문안 */
  early: string;
  /** 지금 문안 — copied 와 다르면 복사한 뒤 바뀐 것 */
  line: string;
  /** 보내지 않고 넘기기로 한 날 */
  skipped: boolean;
  /** 재고 있는 쓰기 시간 — 문제 코드와 시작 시각(ms) */
  /** name·goal 은 다른 탭에서도 무엇을 재는지 보이려고 함께 둔다 */
  timing: { key: string; at: number; name?: string; goal?: number | null } | null;
  /** 다른 날 화면에서 옮겨 온 기록. 취소할 때 쓰려고 두 날의 옮기기 전과 뒤를 함께 둔다 */
  moved: Moved | null;
}

export interface Moved {
  from: string; subject: string;
  /** 쓴 문제가 그날 것인지 */
  wrote: boolean;
  /** 오늘 값이 이미 있거나 오늘 칸에 맞지 않아 그날에 남긴 것의 이름 */
  kept: string[];
  /** 적었던 날의 초안 — 옮기기 전과 뒤 */
  source: Draft; left: Draft;
  /** 오늘 초안 — 옮기기 전과 뒤 */
  before: Draft; after: Draft;
}

const KEY = 'eia_draft:';
const OPENED = 'eia_open:';
const PREP = 'eia_prep';
const KEEP_DAYS = 14;

export const emptyDraft = (): Draft => ({
  mode: null, picked: [], done: [], doneOf: {}, did: '', total: null, audio: '', stuck: '', recall: '', mins: {}, scores: {}, marks: {}, chosen: {}, copied: '', copiedLate: false, early: '', line: '', skipped: false, timing: null, moved: null,
});

/** 저장된 초안. 없거나 읽지 못하면 null */
export function storedDraft(date: string): Draft | null {
  try {
    const text = localStorage.getItem(KEY + date);
    return text ? { ...emptyDraft(), ...JSON.parse(text) } : null;
  } catch { return null; }
}
export const readDraft = (date: string): Draft => storedDraft(date) ?? emptyDraft();

/** 저장하지 못하면(저장 공간 차단 등) false — 화면이 알린다 */
export function saveDraft(date: string, d: Draft): boolean {
  try { localStorage.setItem(KEY + date, JSON.stringify(d)); return true; } catch { return false; }
}

/** 적기 전에 저장이 되는 브라우저인지 미리 본다 — 막혀 있으면 첫 화면에서 알린다 */
export function canSave(): boolean {
  try { localStorage.setItem(PREP + ':try', '1'); localStorage.removeItem(PREP + ':try'); return true; } catch { return false; }
}

export const draftKey = (date: string) => KEY + date;

/** 지난날 화면을 열었을 때의 초안 — 그 뒤에 새로 적은 것만 가려낸다. 새로 고쳐도 남고, 그 화면을 떠나면 지운다 */
export function readOpened(date: string): Draft | null {
  try { const t = sessionStorage.getItem(OPENED + date); return t ? { ...emptyDraft(), ...JSON.parse(t) } : null; } catch { return null; }
}
export function saveOpened(date: string, d: Draft | null): void {
  try { if (d) sessionStorage.setItem(OPENED + date, JSON.stringify(d)); else sessionStorage.removeItem(OPENED + date); } catch { /* 새로 고치면 그때부터 다시 가린다 */ }
}

/** 지금 시간을 재고 있는 날 — 여럿이면 가장 늦게 시작한 것 */
export function timingDay(): { date: string; timing: NonNullable<Draft['timing']> } | null {
  try {
    return Object.keys(localStorage).filter(k => k.startsWith(KEY)).map(k => k.slice(KEY.length))
      .flatMap((date) => { const { timing } = readDraft(date); return timing ? [{ date, timing }] : []; })
      .sort((a, b) => b.timing.at - a.timing.at)[0] ?? null;
  } catch { return null; }
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/**
 * 같은 날짜를 두 탭에서 열었을 때 서로 덮어쓰지 않게 합친다.
 * base = 이 탭이 마지막으로 맞춘 값, mine = 이 탭의 지금 값, stored = 저장된 값(다른 탭이 바꿨을 수 있다).
 * 이 탭에서 바꾼 것만 저장된 값 위에 얹는다 — 분·점수·채점은 칸마다, 끝낸 단계는 단계마다.
 */
export function mergeDraft(base: Draft, mine: Draft, stored: Draft): Draft {
  const cells = (b: Record<string, string>, m: Record<string, string>, s: Record<string, string>) => {
    const out = { ...s };
    for (const k of new Set([...Object.keys(b), ...Object.keys(m)])) {
      if (b[k] === m[k]) continue;
      if (m[k] === undefined) delete out[k]; else out[k] = m[k];
    }
    return out;
  };
  const out = { ...stored } as Draft;
  for (const k of Object.keys(mine) as (keyof Draft)[]) {
    if (!same(base[k], mine[k])) Object.assign(out, { [k]: mine[k] });
  }
  out.mins = cells(base.mins, mine.mins, stored.mins);
  out.scores = cells(base.scores, mine.scores, stored.scores);
  out.marks = cells(base.marks, mine.marks, stored.marks);
  out.chosen = cells(base.chosen, mine.chosen, stored.chosen);
  out.done = [...stored.done.filter(x => mine.done.includes(x) || !base.done.includes(x)),
    ...mine.done.filter(x => !base.done.includes(x) && !stored.done.includes(x))];
  return out;
}

/** 아직 채우지 않은 자리가 남은 문안인지 */
const hasBlank = (line: string) => /_|○\/×|들음\/안 들음/.test(line);

/** 아무것도 적지 않은 초안인지. 예전 초안은 총 학습이 ''로 비어 있다 */
export const isEmptyDraft = (d: Draft) => same({ ...d, mode: null, line: '', total: d.total || null }, emptyDraft());

/** 보내야 할 것이 남은 까닭. open = 복사하지 않았거나 빈칸이 있는 채 복사, changed = 복사한 뒤 바뀜, '' = 남은 것 없음 */
export function unsentState(date: string): '' | 'open' | 'changed' {
  const d = readDraft(date);
  if (d.skipped || isEmptyDraft(d)) return '';
  if (!d.copied || hasBlank(d.copied)) return 'open';
  return d.line && d.line !== d.copied ? 'changed' : '';
}

/** 그날 문안에 빈칸으로 남은 것의 이름 */
export function blankNames(date: string): string[] {
  const [day = '', did = '', ...rest] = readDraft(date).line.split(' | ');
  const names = rest.flatMap(part => {
    if (part.startsWith('막힌 곳')) return part === '막힌 곳 ____' ? ['막힌 곳'] : [];
    if (part.includes('들음/안 들음')) return ['음원'];
    if (part.includes('○/×')) return ['자료 없이 말하기'];
    return part.replace(/^점수 /, '').split('·').filter(x => x.includes('_'))
      .map(x => x.replace(/^총.*/, '총 시간').replace(/ _+분$/, ' 시간').replace(/ _+\/\d+$/, ' 점수'));
  });
  return [...(day.includes('__') ? ['과목'] : []), ...(did.includes('____') ? ['한 일'] : []), ...names];
}

/** 오늘보다 앞선 날 가운데 적다가 보내지 않은 날, 먼저 지워질 오래된 것부터 */
export function unsentDays(today: string): string[] {
  try {
    return Object.keys(localStorage).filter(k => k.startsWith(KEY)).map(k => k.slice(KEY.length))
      .filter(d => d < today && unsentState(d)).sort();
  } catch { return []; }
}

/** 앞선 14일에 적은 막힌 곳, 최근 것부터. 「없음」은 뺀다 */
export function pastStuck(date: string): { date: string; text: string; picked: string[] }[] {
  return Array.from({ length: KEEP_DAYS }, (_, i) => addDays(date, -1 - i)).map(d => {
    const { stuck, picked } = readDraft(d);
    return { date: d, text: stuck.trim(), picked };
  }).filter(x => x.text && x.text !== '없음');
}

/** 14일이 지난 초안을 지운다. 지금 열어 둔 날(keep)은 남긴다. 지운 것 가운데 보내지 않은 날을 돌려준다 */
export function pruneDrafts(today: string, keep: string): string[] {
  try {
    const old = addDays(today, -KEEP_DAYS);
    const days = Object.keys(localStorage).filter(k => k.startsWith(KEY)).map(k => k.slice(KEY.length)).filter(d => d < old && d !== keep);
    const lost = days.filter(d => unsentState(d)).sort();
    days.forEach(d => localStorage.removeItem(KEY + d));
    return lost;
  } catch { return []; /* 저장 공간을 못 쓰면 지울 것도 없다 */ }
}
/** 초안이 지워질 때까지 남은 날 — 1 이면 내일 */
export const daysLeft = (date: string, today: string) => KEEP_DAYS + 1 - daysBetween(date, today);

/** 시작 전 준비에서 열어 본 항목 */
export function readPrep(): string[] {
  try { return JSON.parse(localStorage.getItem(PREP) ?? '[]'); } catch { return []; }
}
export function savePrep(list: string[]): void {
  try { localStorage.setItem(PREP, JSON.stringify(list)); } catch { /* 표시만 사라진다 */ }
}

/** 고정한 자료 — 자료 탭에서 고정하면 오늘 화면에도 나온다. 이 기기의 브라우저에만 남는다 */
export interface Pin { href: string; text: string }
const PINS = 'eia_pins';
export function readPins(): Pin[] {
  try {
    const list = JSON.parse(localStorage.getItem(PINS) ?? '[]');
    return Array.isArray(list) ? list.filter(p => typeof p?.href === 'string' && typeof p.text === 'string') : [];
  } catch { return []; }
}
export function savePins(list: Pin[]): void {
  try { localStorage.setItem(PINS, JSON.stringify(list)); } catch { /* 이번 화면에서만 남는다 */ }
}

/** 마지막으로 본 환평준비 주소 — 문서의 「환평준비로」가 이리로 돌아온다 */
const LAST = 'eia_last';
export function saveLast(path: string): void {
  try { localStorage.setItem(LAST, path); } catch { /* 돌아갈 때 오늘 화면이 열린다 */ }
}
export function readLast(): string {
  try { const p = localStorage.getItem(LAST) ?? ''; return /^\/eia-study(\?|$)/.test(p) ? p : '/eia-study'; } catch { return '/eia-study'; }
}

/** 숫자 칸의 잘못을 고칠 점으로. 비었거나 맞으면 '' */
export function numberError(v: string | undefined, max: number, unit: string): string {
  const s = (v ?? '').trim();
  if (!s) return '';
  if (/^\d+(\.\d)?$/.test(s)) return Number(s) > max ? `${max}${unit} 이하만 입력` : '';
  if (/^\d+\.$/.test(s)) return '소수점 뒤 숫자까지 입력';
  if (/^\d+\.\d{2,}$/.test(s)) return '소수 첫째 자리까지만 입력';
  if (/^\d+,\d$/.test(s)) return `쉼표 대신 점을 써서 ${s.replace(',', '.')} 입력`;
  if (/^[-−–]\s*\d/.test(s)) return '빼기 기호를 지우고 0 이상으로 입력';
  const hour = unit === '분' && s.match(/^(\d+)\s*(?:시간|:)\s*(\d*)\s*분?$/);
  if (hour) return `분으로 바꿔 ${Number(hour[1]) * 60 + Number(hour[2])} 입력`;
  const tail = s.match(/^(\d+(?:\.\d)?)\s*([^\d.,].{0,5})$/);
  return tail ? `「${tail[2]}」 지우고 ${tail[1]} 입력` : '숫자만 입력';
}

/** 뜻이 분명한 잘못만 바른 값으로. 짐작해야 하거나 고쳐도 범위를 넘으면 '' */
export function numberFix(v: string | undefined, max: number, unit: string): string {
  const s = (v ?? '').trim();
  if (!numberError(s, max, unit)) return '';
  const hour = unit === '분' && s.match(/^(\d+)\s*(?:시간|:)\s*(\d*)\s*분?$/);
  const right = hour ? String(Number(hour[1]) * 60 + Number(hour[2]))
    : /^\d+\.$/.test(s) ? s.slice(0, -1)
      : /^\d+,\d$/.test(s) ? s.replace(',', '.')
        : /^\d+\.\d{2,}$/.test(s) ? String(Math.round(Number(s) * 10) / 10)
          : s.match(/^(\d+(?:\.\d)?)\s*[^\d.,].{0,5}$/)?.[1] ?? '';
  return right && !numberError(right, max, unit) ? right : '';
}
