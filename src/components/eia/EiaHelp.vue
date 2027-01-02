<script setup lang="ts">
// 도움말 — 하루를 쓰는 순서, 화면에 나오는 말, 단축키
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import EiaDialog from '@/components/eia/EiaDialog.vue';
import { ChevronDown } from 'lucide-vue-next';
import { TEXT_BTN, keyName } from '@/components/eia/ui';
import { WORDS, wordsIn, type Word } from '@/components/eia/words';

/** 자료를 올린 시각 */
defineProps<{ updated?: string }>();
const route = useRoute();
const on = computed(() => route.query.show === 'help');
/** 펼쳐 둔 단계에 나온 말을 먼저 보이고 나머지는 접는다 */
const here = ref<Word[]>([]);
watch(on, (v) => { if (v) here.value = wordsIn(document.querySelector('[id^="eia-body-"]')?.closest('li')); }, { immediate: true });
const rest = computed(() => WORDS.filter(w => !here.value.includes(w)));

const STEPS = [
  '「오늘」에서 「지금」이 붙은 단계를 펼쳐 그대로 합니다. 끝나면 「끝냄」을 누릅니다.',
  '시간, 점수, 막힌 곳은 그 단계에서 바로 적습니다. 마지막 「기록」 단계에 저절로 모입니다.',
  '「기록」에서 문안을 복사해 21:30(WIB) 전에 환평 봇에 붙여넣습니다.',
  '더 볼 것이 있으면 「자료」에서 주제, 문항 번호, 조문 번호로 찾습니다.',
];
const KEYS = [
  ['ctrl', 'Enter', '단계 끝냄, 기록 단계에서는 문안 복사', '오늘'],
  ['', 'Enter', '다음 빈칸', '오늘의 기록 단계'],
  ['alt', 'T', '시간 재기 시작과 끝', '오늘의 펼친 단계'],
  ['alt', '↑ ↓', '앞 단계, 다음 단계 펼치기', '오늘'],
  ['alt', '[', '전날', '오늘'],
  ['alt', ']', '다음 날', '오늘'],
  ['alt', '/', '자료 찾기, 이어서 ↓ 로 결과 이동', '모든 탭'],
] as const;
const CASES = [
  ['다른 날 화면에 적었을 때', '위쪽 띠의 「적은 값을 오늘 기록으로 옮기기」를 누릅니다. 오늘 기록의 빈칸만 채웁니다.'],
  ['21:30(WIB)을 넘겼을 때', '그날 기록을 열어 그대로 복사합니다. 문안 앞에 「원장 정정 요청」이 저절로 붙습니다.'],
  ['시간 재기를 끄지 않았을 때', '「끝냄」을 누르면 넣을 시간을 묻습니다. 목표 시간, 잰 시간, 빈칸 가운데 고릅니다.'],
  ['「끝냄」을 잘못 눌렀을 때', '그 단계의 「끝냄 취소」를 누릅니다. 적은 값은 그대로입니다.'],
  ['기기를 바꿨을 때', '적은 값은 기기마다 따로 남습니다. 그날 기록은 적던 기기에서 보냅니다.'],
];
</script>

<template>
  <EiaDialog :on="on" label="도움말">
    <div class="mt-4 grid gap-x-10 gap-y-6 text-sm md:grid-cols-2">
      <section aria-labelledby="eia-help-1">
        <h3 id="eia-help-1" class="font-semibold">하루 쓰는 순서</h3>
        <ol class="mt-2 list-decimal space-y-2 pl-5 leading-relaxed"><li v-for="s in STEPS" :key="s">{{ s }}</li></ol>
        <h3 class="mt-6 font-semibold">이럴 때는</h3>
        <dl class="mt-1 divide-y divide-border"><div v-for="[when, how] in CASES" :key="when" class="py-2"><dt class="font-medium">{{ when }}</dt><dd class="text-muted-foreground">{{ how }}</dd></div></dl>
      </section>
      <section aria-labelledby="eia-help-2">
        <h3 id="eia-help-2" class="font-semibold">화면에 나오는 말</h3>
        <template v-if="here.length">
          <p class="mt-1 text-muted-foreground">지금 펼친 단계에 나온 말</p>
          <dl class="divide-y divide-border">
            <div v-for="{ term, what } in here" :key="term" class="py-2"><dt class="font-medium">{{ term }}</dt><dd class="text-muted-foreground">{{ what }}</dd></div>
          </dl>
        </template>
        <details :open="!here.length" class="group mt-1">
          <summary v-if="here.length" :class="[TEXT_BTN, '-ml-2 cursor-pointer list-none [&::-webkit-details-marker]:hidden']">다른 말 {{ rest.length }}개<ChevronDown class="size-4 transition-transform group-open:rotate-180" aria-hidden="true" /></summary>
          <summary v-else class="sr-only" tabindex="-1">모두 {{ rest.length }}개</summary>
          <dl class="divide-y divide-border">
            <div v-for="{ term, what } in rest" :key="term" class="py-2"><dt class="font-medium">{{ term }}</dt><dd class="text-muted-foreground">{{ what }}</dd></div>
          </dl>
        </details>
        <h3 class="mt-6 font-semibold pointer-coarse:hidden">단축키</h3>
        <dl class="mt-1 divide-y divide-border pointer-coarse:hidden">
          <div v-for="[mod, name, what, where] in KEYS" :key="what" class="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-3 py-2">
            <dt><kbd class="font-sans font-semibold">{{ mod ? keyName(mod, name) : name }}</kbd></dt>
            <dd>{{ what }} <span class="text-muted-foreground">({{ where }})</span></dd>
          </div>
        </dl>
        <p v-if="updated" class="mt-3 text-muted-foreground">자료 갱신 : {{ updated }}</p>
      </section>
    </div>
  </EiaDialog>
</template>
