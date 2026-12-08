-- Third-party apps that only read learning activity (e.g. a gamification app): they sign in through the OAuth 2.1
-- server like Claude does (ui/src/lib/Consent.svelte), but their client_id is listed here. Their tokens see no row of
-- any table and get muisti_progress() instead: a stable, read-only view without card contents.
-- Adding an app: create the client in Supabase → Authentication → OAuth Server, then
--   insert into public.oauth_limited_clients values ('<client_id>', '<name>');

create table public.oauth_limited_clients (
  client_id text primary key,
  name text
);
alter table public.oauth_limited_clients enable row level security;  -- no policies: dashboard and service key only

-- security definer: the policies below run as the user, who cannot read the table itself
create function public.muisti_limited_client(p_client text) returns boolean
language sql stable security definer set search_path = '' as $$
  select p_client is not null and exists (select 1 from public.oauth_limited_clients where client_id = p_client)
$$;
revoke execute on function public.muisti_limited_client(text) from public, anon;
grant execute on function public.muisti_limited_client(text) to authenticated;

do $$
declare t text;
begin
  foreach t in array array['notes', 'cards', 'revlog', 'decks', 'deck_configs', 'notetypes', 'config', 'sync_state',
                           'push_subscriptions'] loop
    execute format('create policy no_limited_clients on public.%I as restrictive for all to authenticated '
                   'using (not (select public.muisti_limited_client(auth.jwt() ->> ''client_id'')))', t);
  end loop;
end $$;
create policy no_limited_clients on storage.objects as restrictive for all to authenticated
  using (not (select public.muisti_limited_client(auth.jwt() ->> 'client_id')));

-- The signed-in user's learning activity. `reviews`: revlog entries after p_since (ms timestamp = id), oldest first,
-- at most 1000; call again with next_since until it comes back empty, so nothing is counted twice.
-- type: 0 learn, 1 review, 2 relearn, 3 filtered deck, 4 manual reschedule (not studying). ease: 1 again … 4 easy.
create function public.muisti_progress(p_since bigint default 0) returns jsonb
language sql stable security definer set search_path = '' as $$
  with r as (
    select r.id, r.ease, r.type, r.time as ms, split_part(d.data ->> 'name', '::', 1) as deck
    from public.revlog r
    left join public.cards c on c.user_id = r.user_id and c.id = r.cid
    left join public.decks d on d.user_id = r.user_id and d.id = coalesce(nullif(c.odid, 0), c.did)
    where r.user_id = auth.uid() and not r.deleted and r.id > p_since
    order by r.id
    limit 1000
  )
  select jsonb_build_object(
    'user', auth.uid(),
    'totals', (select jsonb_build_object('cards', count(*), 'mature', count(*) filter (where ivl >= 21))
               from public.cards where user_id = auth.uid() and not deleted)
              || (select jsonb_build_object('reviews', count(*), 'first_review', min(id))
                  from public.revlog where user_id = auth.uid() and not deleted),
    'reviews', coalesce((select jsonb_agg(to_jsonb(r) order by r.id) from r), '[]'::jsonb),
    'next_since', coalesce((select max(id) from r), p_since)
  )
$$;
revoke execute on function public.muisti_progress(bigint) from public, anon;
grant execute on function public.muisti_progress(bigint) to authenticated;
