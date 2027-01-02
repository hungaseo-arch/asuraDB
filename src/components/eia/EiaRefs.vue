<script setup lang="ts">
// 볼 자료 목록 — 한 줄을 누르면 그 카드·문항 위치가 새 탭에 바로 열린다
import { computed } from 'vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import { refRows } from '@/components/eia/refs';
import type { EiaStudy, Refs } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; refs: Partial<Refs> }>();

const rows = computed(() => refRows(props.data, props.refs));
</script>

<template>
  <ul class="divide-y divide-border">
    <li v-for="(r, i) in rows" :key="r.key" class="flex flex-wrap items-baseline gap-x-3 py-2 pointer-coarse:py-0.5">
      <span class="w-16 shrink-0 text-xs text-muted-foreground"><span :class="r.kind === rows[i - 1]?.kind && 'sr-only'">{{ r.kind }}</span></span>
      <EiaLink :href="r.href" class="min-w-0 flex-1 basis-40">{{ r.text }}</EiaLink>
    </li>
  </ul>
</template>
