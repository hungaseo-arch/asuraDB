<script setup lang="ts">
// 볼 자료 목록 — 한 줄을 누르면 그 카드·문항 위치가 새 탭에 바로 열린다
import { computed } from 'vue';
import { ExternalLink } from 'lucide-vue-next';
import { openDoc, openSummary, type EiaStudy, type Refs } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; refs: Partial<Refs> }>();

const rows = computed(() => [
  ...(props.refs.cards ?? []).map(n => ({
    key: `c${n}`, kind: '핵심카드', text: `카드 ${n}. ${props.data.cards.find(c => c.no === n)!.title}`, open: () => openDoc('cards', `c${n}`),
  })),
  ...(props.refs.items ?? []).map((n) => {
    const i = props.data.items.find(x => x.no === n)!;
    return { key: `i${n}`, kind: '100선', text: `${n}. ${i.title}`, open: () => openSummary(`ep${String(i.ep).padStart(2, '0')}`, n) };
  }),
  ...(props.refs.extra ?? []).map(n => ({
    key: `s${n}`, kind: '보강 분야', text: props.data.extra.find(e => e.no === n)!.title, open: () => openDoc('extra', `s${n}`),
  })),
  ...(props.refs.laws ?? []).map(k => ({
    key: `l${k}`, kind: '법령 요약', text: props.data.laws[k], open: () => openDoc(`law${k}`),
  })),
]);
</script>

<template>
  <ul class="divide-y divide-border">
    <li v-for="r in rows" :key="r.key">
      <button type="button" class="group flex w-full items-baseline gap-3 py-2 text-left text-sm" @click="r.open()">
        <span class="w-16 shrink-0 text-xs text-muted-foreground">{{ r.kind }}</span>
        <span class="min-w-0 flex-1 text-primary group-hover:underline">{{ r.text }}</span>
        <ExternalLink :size="14" class="shrink-0 self-center text-muted-foreground" aria-hidden="true" />
      </button>
    </li>
  </ul>
</template>
