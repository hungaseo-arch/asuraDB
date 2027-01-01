<script setup lang="ts">
// 접고 펼치는 카드 — 접힌 상태에서도 hint 로 핵심 한 줄을 보인다.
// 브라우저 기본 <details> 라 키보드 조작과 페이지 안 찾기(Ctrl+F)가 그대로 된다.
import { ChevronDown } from 'lucide-vue-next';

defineProps<{ title: string; hint?: string; open?: boolean }>();
</script>

<template>
  <details :open="open" class="group/fold rounded-xl border border-border bg-card">
    <summary class="grid cursor-pointer list-none grid-cols-[minmax(0,1fr)_1rem] items-center gap-x-3 rounded-xl p-4 transition-colors hover:bg-secondary group-open/fold:rounded-b-none sm:grid-cols-[14rem_minmax(0,1fr)_1rem] sm:px-5 [&::-webkit-details-marker]:hidden">
      <h2 class="text-base font-bold text-foreground">{{ title }}</h2>
      <p class="row-start-2 mt-0.5 text-sm tabular-nums text-muted-foreground sm:row-start-auto sm:mt-0">{{ hint }} <slot name="badge" /></p>
      <ChevronDown :size="16" class="col-start-2 row-span-2 row-start-1 text-muted-foreground transition-transform group-open/fold:rotate-180 sm:col-start-3 sm:row-span-1" aria-hidden="true" />
    </summary>
    <div class="border-t border-border px-4 pb-4 pt-3 sm:px-5 sm:pb-5"><slot /></div>
  </details>
</template>
