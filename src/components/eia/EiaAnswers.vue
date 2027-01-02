<script setup lang="ts">
// 말한 뒤에만 여는 답 — 누르기 전에는 문제만 보인다
import { ref } from 'vue';
import { Eye, EyeOff } from 'lucide-vue-next';
import { LINK, SMALL_BTN } from '@/components/eia/ui';
import { shortDay } from '@/lib/eiaStudy';

export interface Answer { key: string; title: string; text?: string; note?: string; from?: string; first: string; /** 첫 문장을 공부용으로 정한 것인지 */ own?: boolean; heads?: string; basis?: string }
withDefaults(defineProps<{ list: Answer[]; ask?: string }>(), { ask: '말한 뒤 답 확인' });
defineEmits<{ date: [string] }>();
const open = ref(false);
</script>

<template>
  <div>
    <ul class="divide-y divide-border">
      <li v-for="a in list" :key="a.key" class="py-2.5 first:pt-0">
        <p class="flex flex-wrap items-baseline gap-x-3">
          <b class="font-semibold">{{ a.title }}</b>
          <span v-if="a.note" class="text-xs text-muted-foreground">{{ a.note }}</span>
        </p>
        <p v-if="a.text" class="mt-0.5 max-w-[65ch] leading-relaxed">{{ a.text }}</p>
        <div v-if="open" class="mt-2 max-w-[65ch] rounded-lg bg-secondary px-3 py-2 leading-relaxed text-secondary-foreground">
          <p><span class="text-muted-foreground">첫 문장</span> {{ a.first }}<span v-if="a.own" class="text-muted-foreground"> (공부용으로 정한 문장)</span></p>
          <p v-if="a.heads"><span class="text-muted-foreground">대제목</span> {{ a.heads }}</p>
          <p v-if="a.basis"><span class="text-muted-foreground">근거</span> {{ a.basis }}</p>
          <button v-if="a.from" type="button" :class="[LINK, 'mt-1']" @click="$emit('date', a.from)">{{ shortDay(a.from) }} 화면 보기</button>
        </div>
      </li>
    </ul>
    <!-- 답을 연 뒤에만 보일 것(근거를 찾을 자료) -->
    <slot v-if="open" />
    <button type="button" :class="[SMALL_BTN, 'mt-2']" :aria-expanded="open" @click="open = !open">
      <component :is="open ? EyeOff : Eye" aria-hidden="true" />{{ open ? '답 가리기' : ask }}
    </button>
  </div>
</template>
