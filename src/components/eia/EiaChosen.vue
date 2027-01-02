<script setup lang="ts">
// 쓰기 단계에서 고른 문제 — 채점할 때 무엇을 썼는지와 답이 있는 자리를 보인다
import { computed } from 'vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import { summaryHref } from '@/lib/eiaStudy';

const props = defineProps<{ list: { key: string; text: string; item?: { no: number; ep: number } }[] }>();
const shown = computed(() => props.list.filter(c => c.text));
</script>

<template>
  <div v-if="shown.length">
    <h4 class="font-semibold">내가 쓴 문제</h4>
    <ul class="mt-1 divide-y divide-border">
      <li v-for="c in shown" :key="c.key" class="flex flex-wrap items-baseline gap-x-3 py-1.5">
        <span class="w-10 shrink-0 text-muted-foreground">{{ c.key }}</span><span class="min-w-0 flex-1 basis-40 wrap-anywhere">{{ c.text }}</span>
        <EiaLink v-if="c.item" :href="summaryHref(`ep${String(c.item.ep).padStart(2, '0')}`, c.item.no)">답 보기<span class="sr-only">{{ ' ' + c.text }}</span></EiaLink>
      </li>
    </ul>
  </div>
</template>
