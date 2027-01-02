<script setup lang="ts">
// 새로 뜬 오류를 화면 낭독기에도 알린다. 적는 동안 글자마다 읽지 않게 손을 멈춘 뒤 새로 생긴 것만 한 번 읽는다
import { onUnmounted, ref, watch } from 'vue';

const props = defineProps<{ list: string[] }>();
const said = ref('');
let known = props.list;
let wait: number | undefined;
onUnmounted(() => clearTimeout(wait));
watch(() => props.list.join('\n'), () => {
  clearTimeout(wait);
  wait = window.setTimeout(() => {
    said.value = props.list.filter(a => !known.includes(a)).join(' ');
    known = props.list;
  }, 1000);
});
</script>

<template>
  <p class="sr-only" role="status">{{ said }}</p>
</template>
