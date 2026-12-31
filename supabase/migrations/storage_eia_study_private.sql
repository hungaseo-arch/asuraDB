-- 2026-12-31 — ‘환평준비’ 탭 자료: private 버킷 `eia-study`
-- 읽기는 app_metadata.eia_study = true 인 계정만(역할과 무관 — super_admin 이라도 이 값이 없으면 못 읽는다).
-- user_metadata 는 본인이 바꿀 수 있어 쓰지 않는다.
-- 업로드·수정·삭제 정책은 만들지 않는다(service_role 전용: scripts/build_eia_study.py --upload). 멱등.
insert into storage.buckets (id, name, public)
values ('eia-study', 'eia-study', false)
on conflict (id) do update set public = false;

drop policy if exists "eia-study read by flag" on storage.objects;
create policy "eia-study read by flag"
  on storage.objects for select
  to authenticated
  using (
    bucket_id = 'eia-study'
    and (auth.jwt() -> 'app_metadata' ->> 'eia_study') = 'true'
  );
