<script setup lang="ts">
// 지난 14일에 이 기기에 적은 막힌 곳 — 누적 복기와 금요일 과목 고르기에서 다시 본다
import { shortDay } from '@/lib/eiaStudy';

defineProps<{ list: { date: string; subject: string; text: string }[] }>();
</script>

<template>
  <div>
    <h4 class="font-semibold">지난 막힌 곳</h4>
    <ul v-if="list.length" class="mt-1 max-w-[65ch] divide-y divide-border">
      <li v-for="x in list" :key="x.date" class="flex flex-wrap gap-x-3 py-1.5">
        <span class="tabular-nums text-muted-foreground">{{ shortDay(x.date) }} {{ x.subject }}</span><span class="min-w-0 wrap-anywhere">{{ x.text }}</span>
      </li>
    </ul>
    <p v-else class="mt-1 text-muted-foreground">지난 14일 동안 이 기기에 적은 막힌 곳이 없습니다.</p>
  </div>
</template>
