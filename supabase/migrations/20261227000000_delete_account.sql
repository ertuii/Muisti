-- "Konto löschen" in the settings (web app and desktop). The files (bucket "media") are removed by the app first,
-- through the storage API; every table hangs on auth.users with "on delete cascade".
-- p_confirm false: only checks that deleting would work, so the app never removes the files and then fails here.
-- Only the person's own sign-in may do this: tokens of connected apps (Claude, others) carry a client_id.
create function public.delete_account(p_confirm boolean default false) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null or auth.jwt() ->> 'client_id' is not null then
    raise exception 'Nicht angemeldet';
  end if;
  if p_confirm then
    delete from auth.users where id = auth.uid();
  end if;
end $$;
revoke execute on function public.delete_account(boolean) from public, anon;
grant execute on function public.delete_account(boolean) to authenticated;
