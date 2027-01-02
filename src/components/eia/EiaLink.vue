<script setup lang="ts">
// 환평준비의 링크는 모두 이 모양 — 늘 밑줄, 새 탭으로 열린다는 아이콘과 낭독 문구가 붙는다
import { ExternalLink } from 'lucide-vue-next';
import { LINK } from '@/components/eia/ui';

defineProps<{ href: string }>();
</script>

<template>
  <a
    :href="href" target="_blank" rel="noopener"
    :class="[LINK, 'max-w-full']"
  >
    <span class="min-w-0 wrap-anywhere"><slot /></span>
    <ExternalLink class="size-3.5 shrink-0" aria-hidden="true" />
    <span class="sr-only">(새 탭)</span>
  </a>
</template>
