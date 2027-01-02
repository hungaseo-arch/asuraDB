<script setup lang="ts">
// 자료 없이 말하기(인출) — 말한 단계와 기록 단계가 같은 값을 쓴다
import { useId } from 'vue';
import { chip } from '@/components/eia/ui';
import type { EiaDay } from '@/components/eia/useEiaDay';

defineProps<{ day: EiaDay }>();
const label = useId();
</script>

<template>
  <div role="group" :aria-labelledby="label">
    <p :id="label" class="mb-1 text-xs text-muted-foreground">자료 없이 말하기(인출)</p>
    <div class="flex flex-wrap gap-2"><button v-for="[v, name] in [['○', '성공'], ['×', '실패']]" :key="v" type="button" :aria-pressed="day.draft.recall === v" :class="chip(day.draft.recall === v)" @click="day.draft.recall = day.draft.recall === v ? '' : v">{{ v }} {{ name }}</button></div>
    <p v-if="!day.needRecall.value && !day.draft.recall" class="mt-1 text-xs text-muted-foreground">복습일이 된 문제가 없는 날이라 누르지 않으면 「해당 없음」으로 들어갑니다.</p>
  </div>
</template>
