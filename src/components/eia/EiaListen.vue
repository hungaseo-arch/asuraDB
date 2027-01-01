<script setup lang="ts">
// 음원 듣기 버튼 — 누르면 화면 아래 재생 줄에서 열린다
import { computed } from 'vue';
import { Headphones } from 'lucide-vue-next';
import { TEXT_BTN } from '@/components/eia/ui';
import { play, playing } from '@/components/eia/player';

const props = defineProps<{ ep: string; label?: string }>();
const on = computed(() => playing.value?.ep === props.ep);
</script>

<template>
  <button type="button" :class="[TEXT_BTN, '-mx-2 text-left']" :data-listen="ep" @click="play(ep)">
    <Headphones :size="14" class="shrink-0" aria-hidden="true" />
    <span><span v-if="!label" class="sr-only">{{ ep }} </span>{{ label ?? '듣기' }}<span v-if="on" class="font-normal text-muted-foreground"> · 재생 줄에 열림</span></span>
  </button>
</template>
