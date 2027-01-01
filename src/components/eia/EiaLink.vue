<script setup lang="ts">
// 환평준비의 링크는 모두 이 모양 — 늘 밑줄, 새 탭으로 열린다는 아이콘과 낭독 문구가 붙는다
import { ExternalLink } from 'lucide-vue-next';

defineProps<{ href: string }>();
</script>

<template>
  <a
    :href="href" target="_blank" rel="noopener"
    class="inline-flex items-center gap-1 rounded-sm text-sm text-primary underline decoration-primary/40 underline-offset-4 hover:decoration-primary pointer-coarse:min-h-11 pointer-coarse:min-w-11"
  >
    <span class="min-w-0"><slot /></span>
    <ExternalLink :size="14" class="shrink-0" aria-hidden="true" />
    <span class="sr-only">(새 탭)</span>
  </a>
</template>
