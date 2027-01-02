// 볼 자료 번호를 이름과 주소로 — 목록(EiaRefs)과 한 줄 요약이 같이 쓴다
import { docHref, summaryHref, type EiaStudy, type Refs } from '@/lib/eiaStudy';

export function refRows({ cards, items, extra, laws }: EiaStudy, refs: Partial<Refs>) {
  const out: { key: string; kind: string; text: string; href: string }[] = [];
  // 노트에 적힌 번호가 목록에 없으면 그 줄만 건너뛴다
  for (const n of refs.cards ?? []) {
    const c = cards.find(x => x.no === n);
    if (c) out.push({ key: `c${n}`, kind: '핵심카드', text: `카드 ${n}. ${c.title}`, href: docHref('cards', `c${n}`) });
  }
  for (const n of refs.items ?? []) {
    const i = items.find(x => x.no === n);
    if (i) out.push({ key: `i${n}`, kind: '100선', text: `${n}. ${i.title}`, href: summaryHref(`ep${String(i.ep).padStart(2, '0')}`, n) });
  }
  for (const n of refs.extra ?? []) {
    const e = extra.find(x => x.no === n);
    if (e) out.push({ key: `s${n}`, kind: '보강 분야', text: e.title, href: docHref('extra', `s${n}`) });
  }
  for (const k of refs.laws ?? []) {
    if (laws[k]) out.push({ key: `l${k}`, kind: '법령 요약', text: laws[k], href: docHref(`law${k}`) });
  }
  return out;
}

/** 접혀 있을 때 보일 한 줄 — 첫 자료의 이름과 나머지 개수 */
export function refsText(data: EiaStudy, refs: Partial<Refs>): string {
  const [first, ...rest] = refRows(data, refs);
  return first ? first.text + (rest.length ? ` 외 ${rest.length}개` : '') : '';
}
