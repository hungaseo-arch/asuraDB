<script setup lang="ts">
// 막힌 곳 — 채점·설명하다 바로 적고, 기록 단계가 같은 값을 쓴다
import { ref } from 'vue';
import { PIPE, SMALL_BTN } from '@/components/eia/ui';
import type { EiaDay } from '@/components/eia/useEiaDay';

const props = defineProps<{ day: EiaDay; id: string }>();
const input = ref<HTMLInputElement>();
function none() {
  props.day.draft.stuck = '없음';
  input.value?.focus(); // 누른 버튼이 사라진다
}
</script>

<template>
  <div class="form-field max-w-xl">
    <label :for="id">막힌 곳</label>
    <input :id="id" ref="input" v-model="day.draft.stuck" type="text" autocomplete="off">
    <p v-if="day.draft.stuck.includes('|')" class="pl-3 text-xs text-muted-foreground">{{ PIPE }}</p>
    <div v-if="!day.draft.stuck"><button type="button" :class="[SMALL_BTN, 'mt-1 text-xs']" @click="none">없었으면 「없음」 넣기</button></div>
  </div>
</template>
