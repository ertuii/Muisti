-- muisti_due_count (reminder, icon badge and muisti_progress totals.due_today) now honours per-deck limit overrides
-- like the app (web/sched.js limits, Anki v3): newLimitToday / reviewLimitToday for today, else newLimit /
-- reviewLimit, else the preset. Exam pacing sets newLimit, so before this a deck the plan held at 1 new card a
-- day was still counted with the preset's 20, and due_today stayed above the app's "Karten fällig heute".

create or replace function public.muisti_due_count(p_uid uuid, p_today int, p_now bigint, p_day_start bigint) returns int
language sql stable security definer set search_path = '' as $$
  with cfg as (
    select
      coalesce((select (val #>> '{}')::bigint from public.config
                where user_id = p_uid and key = 'collapseTime' and not deleted), 1200) as collapse,
      coalesce((select val from public.config
                where user_id = p_uid and key = 'muisti.archived' and not deleted), '[]'::jsonb) as archived
  ),
  dk as (
    select d.id, d.data->>'name' as name, split_part(d.data->>'name', '::', 1) as top, d.data, c.data as conf
    from public.decks d
    left join public.deck_configs c
      on c.user_id = d.user_id and c.id = coalesce((d.data->>'conf')::bigint, 1) and not c.deleted
    where d.user_id = p_uid and not d.deleted
  ),
  lim as (
    select id, name, top,
      greatest(0, coalesce(
          case when (data->'newLimitToday'->>'today')::int = p_today then (data->'newLimitToday'->>'limit')::int end,
          (data->>'newLimit')::int, (conf->'new'->>'perDay')::int, 20)
        - case when (data->'newToday'->>0)::int = p_today then coalesce((data->'newToday'->>1)::int, 0) else 0 end) as new_left,
      greatest(0, coalesce(
          case when (data->'reviewLimitToday'->>'today')::int = p_today then (data->'reviewLimitToday'->>'limit')::int end,
          (data->>'reviewLimit')::int, (conf->'rev'->>'perDay')::int, 200)
        - case when (data->'revToday'->>0)::int = p_today then coalesce((data->'revToday'->>1)::int, 0) else 0 end) as rev_left
    from dk
  ),
  cnt as (
    select did,
      count(*) filter (where queue = 0) as n,
      count(*) filter (where queue in (2, 3) and due <= p_today) as r,
      count(*) filter (where queue in (1, 4) and due <= p_now + (select collapse from cfg)) as l
    from (
      -- buried before today (p_day_start = last rollover) count as back, like web/core.js unburyIfNewDay: the desktop
      -- unburies its own copy without syncing those rows
      select did, due, case when queue in (-2, -3) and mod < p_day_start
        then case type when 0 then 0 when 2 then 2 else case when due > 1000000000 then 1 else 3 end end
        else queue end as queue
      from public.cards
      where user_id = p_uid and not deleted
    ) k
    where queue between 0 and 4
    group by did
  ),
  per_top as (
    select l.top, sum(least(coalesce(c.n, 0), l.new_left)) as n, sum(least(coalesce(c.r, 0), l.rev_left)) as r,
           sum(coalesce(c.l, 0)) as l
    from lim l left join cnt c on c.did = l.id
    group by l.top
  )
  select coalesce(sum(least(p.n, t.new_left) + least(p.r, t.rev_left) + p.l), 0)::int
  from per_top p
  join lim t on t.name = p.top
  where not ((select archived from cfg) @> to_jsonb(t.id))
$$;
revoke execute on function public.muisti_due_count(uuid, int, bigint, bigint) from public, anon, authenticated;
grant execute on function public.muisti_due_count(uuid, int, bigint, bigint) to service_role;
