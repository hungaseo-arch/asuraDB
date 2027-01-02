<script setup lang="ts">
// 가로로 미는 표 상자 — 넘칠 때만 키보드가 멈춘다(밀 것이 없는데 멈추면 헛걸음이다)
import { onMounted, onUnmounted, ref } from 'vue';

defineProps<{ label: string }>();
const box = ref<HTMLElement>();
const over = ref(false);
const watcher = new ResizeObserver(() => { over.value = !!box.value && box.value.scrollWidth > box.value.clientWidth + 1; });
onMounted(() => {
  watcher.observe(box.value!);
  if (box.value!.firstElementChild) watcher.observe(box.value!.firstElementChild);
});
onUnmounted(() => watcher.disconnect());
</script>

<template>
  <div ref="box" class="overflow-x-auto" :tabindex="over ? 0 : undefined" :role="over ? 'region' : undefined" :aria-label="over ? label : undefined"><slot /></div>
</template>
