// 환평준비 화면 세 탭이 같이 쓰는 모양
import { cn } from '@/lib/utils';

export const CARD = 'rounded-xl border border-border bg-card p-4 sm:p-5';
export const H2 = 'text-base font-bold text-foreground';
export const TH = 'py-1.5 pr-3 text-left text-xs font-medium text-muted-foreground';

/** 고르는 버튼 — 화면 전환 · 과목 · ○× */
export const chip = (on: boolean) => cn(
  'inline-flex min-h-9 items-center justify-center rounded-md border px-3 py-1.5 text-sm transition-colors pointer-coarse:min-h-11 pointer-coarse:min-w-11',
  on ? 'border-primary bg-primary-soft font-semibold text-primary' : 'border-border bg-card text-foreground hover:bg-secondary',
);

/** 그 자리에서 바뀌는 글자 버튼 — 밑줄이 있는 링크(EiaLink)와 구분한다 */
export const TEXT_BTN = 'inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-sm font-medium text-primary hover:bg-secondary pointer-coarse:min-h-11 pointer-coarse:min-w-11';
