<script setup lang="ts">
// 자주 보는 자료 고정 — 누르면 자료 탭 맨 위와 오늘 탭의 정보에 나온다
import { Pin, PinOff } from 'lucide-vue-next';
import { isPinned, togglePin } from '@/components/eia/pins';

defineProps<{ href: string; text: string }>();
</script>

<template>
  <button
    type="button" :aria-pressed="isPinned(href)" :aria-label="`${text} 고정`" :title="isPinned(href) ? '고정 풀기' : '맨 위에 고정'"
    :class="['inline-grid size-8 shrink-0 place-items-center rounded-md transition-colors hover:bg-secondary pointer-coarse:size-11', isPinned(href) ? 'bg-primary-soft text-primary' : 'text-muted-foreground']"
    @click="togglePin({ href, text })"
  ><component :is="isPinned(href) ? PinOff : Pin" class="size-4" aria-hidden="true" /></button>
</template>
