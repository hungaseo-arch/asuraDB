<script setup lang="ts">
// 말한 뒤에만 여는 답 — 누르기 전에는 문제만 보인다
import { ref } from 'vue';
import { Eye, EyeOff } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import { shortDay } from '@/lib/eiaStudy';

export interface Answer { key: string; title: string; text?: string; note?: string; from?: string; first: string; heads?: string; basis?: string }
defineProps<{ list: Answer[] }>();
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
          <p><span class="text-muted-foreground">첫 문장</span> {{ a.first }}</p>
          <p v-if="a.heads"><span class="text-muted-foreground">대제목</span> {{ a.heads }}</p>
          <p v-if="a.basis"><span class="text-muted-foreground">근거</span> {{ a.basis }}</p>
          <button v-if="a.from" type="button" class="mt-1 font-medium text-primary underline underline-offset-4 pointer-coarse:min-h-11" @click="$emit('date', a.from)">{{ shortDay(a.from) }} 화면 보기</button>
        </div>
      </li>
    </ul>
    <Button variant="outline" size="sm" class="mt-2" :aria-expanded="open" @click="open = !open">
      <component :is="open ? EyeOff : Eye" />{{ open ? '답 가리기' : '말한 뒤 답 확인' }}
    </Button>
  </div>
</template>
