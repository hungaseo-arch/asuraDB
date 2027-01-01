<script setup lang="ts">
// 환평준비 문서 한 편을 이 탭 전체에 띄운다. 주소(#/eia-doc?open=…&at=…)는 그대로라 새로고침해도 같은 곳이 열린다.
import { onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import DataState from '@/components/ui/DataState.vue';
import { docUrl, fileUrl, isPdf, loadDoc } from '@/lib/eiaStudy';
import { errMsg } from '@/lib/utils';

// 문서 안 위치: c5 · ch6장의2 · t3의2
const ANCHOR = /^[\w가-힣]+$/;
const route = useRoute();
const error = ref<string | null>(null);

function show(html: string, name: string, at: string) {
  // document.open 은 앱의 이벤트까지 걷어 내므로 이 뒤로는 문서만 남는다
  document.open();
  document.write(html);
  document.close();
  const go = (id: string) => document.getElementById(id)?.scrollIntoView();
  if (at) go(at);
  // 문서 안 목차(#c5)를 그대로 두면 앱 주소의 # 을 덮어써 새로고침할 때 문서를 잃는다
  document.addEventListener('click', (e) => {
    const href = (e.target as Element).closest?.('a')?.getAttribute('href') ?? '';
    if (!href.startsWith('#') || !ANCHOR.test(href.slice(1))) return;
    e.preventDefault();
    go(href.slice(1));
    history.replaceState(null, '', docUrl(name, href.slice(1)));
  });
  // 이 탭에서 주소를 직접 바꾸면 앱을 처음부터 다시 연다
  window.addEventListener('hashchange', () => location.reload());
}

async function load() {
  error.value = null;
  try {
    const { open, at } = route.query;
    if (isPdf(open)) { location.replace(await fileUrl(`${open}.pdf`)); return; }
    show(await loadDoc(open), open as string, typeof at === 'string' && ANCHOR.test(at) ? at : '');
  } catch (e) {
    error.value = errMsg(e);
  }
}
onMounted(load);
</script>

<template>
  <main class="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
    <h1 class="text-base font-bold">환평준비 문서</h1>
    <DataState :loading="!error" :error="error" skeleton-class="h-64" @retry="load" />
    <p v-if="error"><RouterLink to="/eia-study" class="text-sm text-primary underline underline-offset-4">환평준비 화면으로</RouterLink></p>
  </main>
</template>
