<script setup lang="ts">
// 잘못 적은 숫자에서 뜻이 분명한 것(「80분」, 「1시간 20분」, 「7,5」)은 바른 값으로 고치는 단추를 함께 둔다
import { computed } from 'vue';
import { SMALL_BTN } from '@/components/eia/ui';
import { numberFix } from '@/lib/eiaDraft';

const props = defineProps<{ value: string | undefined; max: number; unit: string; /** 고친 뒤 초점을 둘 칸 */ to: string }>();
const emit = defineEmits<{ fix: [string] }>();
const right = computed(() => numberFix(props.value, props.max, props.unit));
function fix() {
  emit('fix', right.value);
  document.getElementById(props.to)?.focus(); // 누른 단추가 사라진다
}
</script>

<template>
  <button v-if="right" type="button" :class="[SMALL_BTN, 'mt-1 text-xs']" @click="fix">{{ right }}{{ unit }}으로 고치기</button>
</template>
