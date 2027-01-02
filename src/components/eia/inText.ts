// 본문 찾기 — 제목에 없는 말도 법령·카드·요약서·기출 본문에서 찾는다. 본문은 찾기를 처음 쓸 때 읽는다.
import { computed, ref, shallowRef, watch, type Ref } from 'vue';
import { docUrl, loadFind, type FindRow } from '@/lib/eiaStudy';

export interface Place { key: string; href: string; head: string; count: number; /** 찾은 말의 앞 · 찾은 말 · 뒤. 제목에만 있으면 없다 */ piece?: [string, string, string] }

const esc = (c: string) => c.replace(/[^\p{L}\p{N}]/gu, '\\$&');
/** 띄어쓰기가 달라도 찾는다 — '사후조사' 로 '사후 조사' */
const like = (w: string) => new RegExp([...w].map(esc).join('\\s*'), 'giu');

export function useInText(words: Ref<string[]>) {
  const rows = shallowRef<FindRow[]>([]); // 읽기만 하는 큰 자료라 칸마다 지켜보지 않는다
  const state = ref<'idle' | 'loading' | 'ready' | 'fail'>('idle');
  async function load() {
    if (state.value === 'ready' || state.value === 'loading') return;
    state.value = 'loading';
    try { rows.value = await loadFind(); state.value = 'ready'; } catch { state.value = 'fail'; }
  }
  watch(words, (w) => { if (w.length && state.value === 'idle') void load(); }, { immediate: true });

  const places = computed<Place[]>(() => {
    const list = words.value.map(like);
    if (!list.length) return [];
    const out: (Place & { inHead: boolean; last: boolean })[] = [];
    for (const r of rows.value) {
      const whole = `${r.head} ${r.text}`;
      if (!list.every(re => whole.search(re) >= 0)) continue;
      // 첫 낱말이 제목에만 있으면 본문에 있는 다른 낱말 둘레를 보인다
      const re = list.find(x => r.text.search(x) >= 0);
      const at = re ? r.text.search(re) : 0;
      const word = re ? r.text.slice(at).match(re)![0] : '';
      const from = Math.max(0, at - 30);
      const to = at + word.length + 70;
      out.push({
        key: `${r.open}#${r.at}`, href: docUrl(r.open, r.at || undefined), head: r.head,
        count: re ? r.text.match(re)!.length : 1, inHead: list.every(x => r.head.search(x) >= 0),
        last: r.open === 'doc/exams', // 과목마다 문항이 수백 개라 나온 횟수로 견주면 늘 맨 앞에 온다
        piece: re && [(from ? '… ' : '') + r.text.slice(from, at), word, r.text.slice(at + word.length, to) + (to < r.text.length ? ' …' : '')],
      });
    }
    return out.sort((a, b) => Number(b.inHead) - Number(a.inHead) || Number(a.last) - Number(b.last) || b.count - a.count);
  });
  return { places, state, load };
}
