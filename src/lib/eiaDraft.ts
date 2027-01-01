import { addDays } from '@/lib/eiaStudy';

/**
 * 날짜마다 하나씩 두는 진행·기록 초안. 이 기기의 브라우저에만 남는다(원장 기록은 봇이 맡는다).
 * 분과 점수는 문제 코드('실-단')나 '모의-정책' 으로 나눠 두어, 금요일에 과목을 바꿔도 앞서 적은 값이 지워지지 않는다.
 */
export interface Draft {
  mode: 60 | 240 | null;
  picked: string[];
  /** 끝낸 단계 */
  done: string[];
  did: string; total: string; audio: string; stuck: string; recall: string;
  mins: Record<string, string>;
  scores: Record<string, string>;
  /** 채점표 칸 — '실-단:0' */
  marks: Record<string, string>;
  /** 마지막으로 복사한 문안 */
  copied: string;
}

const KEY = 'eia_draft:';
const PREP = 'eia_prep';
const KEEP_DAYS = 14;

const empty = (): Draft => ({
  mode: null, picked: [], done: [], did: '', total: '', audio: '', stuck: '', recall: '', mins: {}, scores: {}, marks: {}, copied: '',
});

export function readDraft(date: string): Draft {
  try { return { ...empty(), ...JSON.parse(localStorage.getItem(KEY + date) ?? '{}') }; } catch { return empty(); }
}

/** 저장하지 못하면(저장 공간 차단 등) false — 화면이 알린다 */
export function saveDraft(date: string, d: Draft): boolean {
  try { localStorage.setItem(KEY + date, JSON.stringify(d)); return true; } catch { return false; }
}

/** 적기 시작했지만 아직 복사하지 않은 기록이 있는지 */
export function isUnsent(date: string): boolean {
  const d = readDraft(date);
  return !d.copied && JSON.stringify({ ...d, mode: null }) !== JSON.stringify(empty());
}

export function pruneDrafts(today: string): void {
  try {
    const old = KEY + addDays(today, -KEEP_DAYS);
    Object.keys(localStorage).filter(k => k.startsWith(KEY) && k < old).forEach(k => localStorage.removeItem(k));
  } catch { /* 저장 공간을 못 쓰면 지울 것도 없다 */ }
}

/** 시작 전 준비에서 열어 본 항목 */
export function readPrep(): string[] {
  try { return JSON.parse(localStorage.getItem(PREP) ?? '[]'); } catch { return []; }
}
export function savePrep(list: string[]): void {
  try { localStorage.setItem(PREP, JSON.stringify(list)); } catch { /* 표시만 사라진다 */ }
}

/** 숫자 칸의 잘못을 한 문장으로. 비었거나 맞으면 '' */
export function numberError(v: string | undefined, max: number, unit: string): string {
  const s = (v ?? '').trim();
  if (!s) return '';
  if (!/^\d+(\.\d)?$/.test(s)) return '숫자만 입력';
  return Number(s) > max ? `${max}${unit} 이하만 입력` : '';
}
