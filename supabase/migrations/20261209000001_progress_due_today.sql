-- muisti_progress (20261209000000_progress_api.sql) also reports totals.due_today: the reminder's count
-- (muisti_due_count), so the same approximation as the icon badge. The Anki day depends on the user's time zone,
-- which only the caller knows: p_tz (IANA name, default Europe/Berlin). Replaced, not overloaded: PostgREST picks
-- a function by its argument names, and calls with p_since alone keep working.

drop function public.muisti_progress(bigint);

create function public.muisti_progress(p_since bigint default 0, p_tz text default 'Europe/Berlin') returns jsonb
language sql stable security definer set search_path = '' as $$
  with r as (
    select r.id, r.ease, r.type, r.time as ms, split_part(d.data ->> 'name', '::', 1) as deck
    from public.revlog r
    left join public.cards c on c.user_id = r.user_id and c.id = r.cid
    left join public.decks d on d.user_id = r.user_id and d.id = coalesce(nullif(c.odid, 0), c.did)
    where r.user_id = auth.uid() and not r.deleted and r.id > p_since
    order by r.id
    limit 1000
  ),
  -- Anki's day as web-api/reminders.py anki_today / day_start count it: calendar days from the collection's
  -- creation date to now, minus one before the rollover hour, both in p_tz
  cfg as (
    select
      coalesce((select (val #>> '{}')::bigint from public.config
                where user_id = auth.uid() and key = '_crt' and not deleted), 0) as crt,
      coalesce((select (val #>> '{}')::int from public.config
                where user_id = auth.uid() and key = 'rollover' and not deleted), 4) as rollover
  ),
  day as (
    select crt, rollover, ((now() at time zone p_tz) - make_interval(hours => rollover))::date as today from cfg
  )
  select jsonb_build_object(
    'user', auth.uid(),
    'totals', (select jsonb_build_object('cards', count(*), 'mature', count(*) filter (where ivl >= 21))
               from public.cards where user_id = auth.uid() and not deleted)
              || (select jsonb_build_object('reviews', count(*), 'first_review', min(id))
                  from public.revlog where user_id = auth.uid() and not deleted)
              || (select jsonb_build_object('due_today', public.muisti_due_count(
                    auth.uid(),
                    greatest(0, today - (to_timestamp(crt) at time zone p_tz)::date),
                    extract(epoch from now())::bigint,
                    extract(epoch from (today + make_interval(hours => rollover)) at time zone p_tz)::bigint))
                  from day),
    'reviews', coalesce((select jsonb_agg(to_jsonb(r) order by r.id) from r), '[]'::jsonb),
    'next_since', coalesce((select max(id) from r), p_since)
  )
$$;
revoke execute on function public.muisti_progress(bigint, text) from public, anon;
grant execute on function public.muisti_progress(bigint, text) to authenticated;
