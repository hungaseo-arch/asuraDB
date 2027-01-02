<script setup lang="ts">
// 버튼 곁의 단축키 표시 — 글자판이 없는 화면(손가락)에서는 숨긴다
import { keyName } from '@/components/eia/ui';

defineProps<{ mod: 'alt' | 'ctrl'; name: string }>();
</script>

<template>
  <kbd class="font-sans text-xs font-normal opacity-90 pointer-coarse:hidden" aria-hidden="true">{{ keyName(mod, name) }}</kbd>
</template>
