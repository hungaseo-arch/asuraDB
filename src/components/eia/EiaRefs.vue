<script setup lang="ts">
// 볼 자료 목록 — 한 줄을 누르면 그 카드·문항 위치가 새 탭에 바로 열린다
import { computed } from 'vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import { docHref, summaryHref, type EiaStudy, type Refs } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; refs: Partial<Refs> }>();

const rows = computed(() => {
  const { cards, items, extra, laws } = props.data;
  const out: { key: string; kind: string; text: string; href: string }[] = [];
  // 노트에 적힌 번호가 목록에 없으면 그 줄만 건너뛴다
  for (const n of props.refs.cards ?? []) {
    const c = cards.find(x => x.no === n);
    if (c) out.push({ key: `c${n}`, kind: '핵심카드', text: `카드 ${n}. ${c.title}`, href: docHref('cards', `c${n}`) });
  }
  for (const n of props.refs.items ?? []) {
    const i = items.find(x => x.no === n);
    if (i) out.push({ key: `i${n}`, kind: '100선', text: `${n}. ${i.title}`, href: summaryHref(`ep${String(i.ep).padStart(2, '0')}`, n) });
  }
  for (const n of props.refs.extra ?? []) {
    const e = extra.find(x => x.no === n);
    if (e) out.push({ key: `s${n}`, kind: '보강 분야', text: e.title, href: docHref('extra', `s${n}`) });
  }
  for (const k of props.refs.laws ?? []) {
    if (laws[k]) out.push({ key: `l${k}`, kind: '법령 요약', text: laws[k], href: docHref(`law${k}`) });
  }
  return out;
});
</script>

<template>
  <ul class="divide-y divide-border">
    <li v-for="r in rows" :key="r.key" class="flex flex-wrap items-baseline gap-x-3 py-2 pointer-coarse:py-0.5">
      <span class="w-16 shrink-0 text-xs text-muted-foreground">{{ r.kind }}</span>
      <EiaLink :href="r.href" class="min-w-0 flex-1 basis-40">{{ r.text }}</EiaLink>
    </li>
  </ul>
</template>
