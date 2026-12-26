-- Friends (Zusatzfunktion "Freunde"): two people connect with a one-time invite code, compare statistics and send decks.
-- Nobody can find out who has an account: there is no search, a wrong code says the same as an expired one, and only
-- the chosen display name and the id of the connection are ever returned, never an e-mail address or user id.
--
-- No table here is readable by the apps. Everything goes through the friends_* functions below, which check who asks.
-- What a friend sees: the switches in friend_profiles.shares, only while the feature is on (config key
-- betteranki.features), and only what both sides share (friends_mutual).

create table public.friend_profiles (
  user_id uuid primary key references auth.users on delete cascade,
  name text not null check (char_length(name) between 1 and 40),
  shares jsonb not null default '{}',          -- {"activity": true, ...}, keys see friends_save_profile
  hidden_decks bigint[] not null default '{}', -- these decks and everything in them stay private
  tz text not null default 'Europe/Berlin',    -- zone of the device last used: days and hours are counted in it
  seen timestamptz                             -- last sign of life, only kept while "online" is shared
);

create table public.friend_invites (
  id uuid primary key default gen_random_uuid(),
  hash bytea not null unique,  -- sha256 of the code; 60 random bits, so guessing is hopeless without a rate limit
  user_id uuid not null references auth.users on delete cascade,
  expires timestamptz not null default now() + interval '7 days'
);
create index on public.friend_invites (user_id);

create table public.friendships (
  id uuid primary key default gen_random_uuid(),
  a uuid not null references auth.users on delete cascade,
  b uuid not null references auth.users on delete cascade,
  a_mute boolean not null default false,  -- a shares nothing with b
  b_mute boolean not null default false,
  created timestamptz not null default now(),
  check (a < b),
  unique (a, b)
);
create index on public.friendships (b);

create table public.deck_sends (
  id uuid primary key default gen_random_uuid(),  -- the file is <id>.apkg in the bucket "shares"
  friendship_id uuid not null references public.friendships on delete cascade,
  sender uuid not null references auth.users on delete cascade,
  recipient uuid not null references auth.users on delete cascade,
  name text not null check (char_length(name) between 1 and 200),
  cards int not null,
  guids text[] not null,  -- the notes in it: both sides' progress is compared on these
  status text not null default 'uploading' check (status in ('uploading', 'new', 'accepted', 'declined')),
  created timestamptz not null default now()
);
create index on public.deck_sends (friendship_id);
create index on public.deck_sends (recipient, status);
create index on public.deck_sends (sender);

do $$
declare t text;
begin
  foreach t in array array['friend_profiles', 'friend_invites', 'friendships', 'deck_sends'] loop
    execute format('alter table public.%I enable row level security', t);  -- no policies: functions only
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select, delete on public.%I to service_role', t); -- web-api/reminders.py cleans up
  end loop;
end $$;

-- ---------- internal helpers (not callable by the apps) ----------

-- who is asking; third-party apps that only read progress (oauth_limited_clients) are turned away
create function public.friends_me() returns uuid
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null or public.muisti_limited_client(auth.jwt() ->> 'client_id') then
    raise exception 'Nicht angemeldet';
  end if;
  return auth.uid();
end $$;

-- what this person shares right now: nothing without a profile or with the feature switched off
create function public.friends_shares(p_uid uuid) returns text[]
language sql stable security definer set search_path = '' as $$
  select coalesce(array_agg(s.key), '{}')
  from public.friend_profiles p, jsonb_each(p.shares) s
  where p.user_id = p_uid and s.value = 'true'::jsonb
    and exists (select 1 from public.config c where c.user_id = p_uid and c.key = 'betteranki.features'
                and not c.deleted and c.val -> 'friends' = 'true'::jsonb)
$$;

-- you see what you share yourself: the overlap of both, nothing when one of them muted the other
create function public.friends_mutual(f public.friendships) returns text[]
language sql stable security definer set search_path = '' as $$
  select case when f.a_mute or f.b_mute then '{}'::text[] else array(
    select unnest(public.friends_shares(f.a)) intersect select unnest(public.friends_shares(f.b))) end
$$;

create function public.friends_get(p_id uuid) returns public.friendships
language plpgsql stable security definer set search_path = '' as $$
declare f public.friendships; me uuid := public.friends_me();
begin
  select * into f from public.friendships where id = p_id and me in (a, b);
  if not found then raise exception 'Diese Verbindung gibt es nicht mehr.'; end if;
  return f;
end $$;

-- The numbers of one person over the last p_days days, limited to p_fields. Days start at the person's own rollover
-- hour in their own zone, so "today" and the streak are what they see themselves. Retention counts Hard as known for
-- everybody: otherwise the setting "hard_wrong" would make two people incomparable.
create function public.friends_stats(p_uid uuid, p_days int, p_fields text[]) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_tz text; v_hidden bigint[]; v_roll int; v_today date; v_from date;
  r jsonb := '{}';
begin
  select tz, hidden_decks into v_tz, v_hidden from public.friend_profiles where user_id = p_uid;
  select coalesce((select (val #>> '{}')::int from public.config
                   where user_id = p_uid and key = 'rollover' and not deleted), 4) into v_roll;
  v_today := ((now() at time zone v_tz) - make_interval(hours => v_roll))::date;
  v_from := v_today - p_days + 1;

  if 'activity' = any(p_fields) then
    r := r || (
      with log as (
        select ((to_timestamp(id / 1000.0) at time zone v_tz) - make_interval(hours => v_roll))::date as d, cid, id
        from public.revlog where user_id = p_uid and not deleted and ease > 0
      ),
      per_day as (select d, count(*)::int as n from log group by d),
      runs as (select count(*)::int as len, max(d) as last
               from (select d, d - (row_number() over (order by d))::int as g from per_day) x group by g)
      select jsonb_build_object('activity', jsonb_build_object(
        'daily', (select jsonb_agg(coalesce(p.n, 0) order by g.i) from generate_series(0, p_days - 1) g(i)
                  left join per_day p on p.d = v_from + g.i),
        'reviews', (select coalesce(sum(n), 0) from per_day where d >= v_from),
        'days', (select count(*) from per_day where d >= v_from),
        'today', coalesce((select n from per_day where d = v_today), 0),
        'new', (select count(*) from (select min(d) as first from log group by cid) x where first >= v_from),
        'streak', coalesce((select len from runs where last >= v_today - 1 order by last desc limit 1), 0),
        'longest', coalesce((select max(len) from runs), 0))));
  end if;

  if 'time' = any(p_fields) then
    r := r || (
      with per_day as (
        select ((to_timestamp(id / 1000.0) at time zone v_tz) - make_interval(hours => v_roll))::date as d,
               sum(time) / 60000.0 as m
        from public.revlog where user_id = p_uid and not deleted and ease > 0
          and id > extract(epoch from now() - make_interval(days => p_days + 1)) * 1000
        group by 1
      )
      select jsonb_build_object('time', jsonb_build_object(
        'daily', (select jsonb_agg(round(coalesce(p.m, 0), 1) order by g.i) from generate_series(0, p_days - 1) g(i)
                  left join per_day p on p.d = v_from + g.i),
        'minutes', (select round(coalesce(sum(m), 0)) from per_day where d >= v_from))));
  end if;

  if 'retention' = any(p_fields) then  -- the period, and 7-day blocks ending today (at least 12, for the line)
    r := r || (
      with log as (
        select v_today - ((to_timestamp(id / 1000.0) at time zone v_tz) - make_interval(hours => v_roll))::date as ago, ease
        from public.revlog where user_id = p_uid and not deleted and type = 1 and ease > 0
          and id > extract(epoch from now() - make_interval(days => greatest(84, p_days) + 1)) * 1000
      ),
      weeks as (select ago / 7 as w, count(*) as n, count(*) filter (where ease > 1) as ok from log group by 1),
      all_ as (select count(*) as n, count(*) filter (where ease > 1) as ok from log where ago < p_days)
      select jsonb_build_object('retention', jsonb_build_object(
        'pct', (select case when n >= 10 then round(100.0 * ok / n) end from all_),
        'weeks', (select jsonb_agg(case when w.n >= 10 then round(100.0 * w.ok / w.n) end order by g.i desc)
                  from generate_series(0, greatest(12, p_days / 7) - 1) g(i) left join weeks w on w.w = g.i))));
  end if;

  if 'cards' = any(p_fields) then
    r := r || (
      select jsonb_build_object('cards', jsonb_build_object(
        'total', count(*), 'new', count(*) filter (where type = 0),
        'mature', count(*) filter (where type <> 0 and ivl >= 21),
        'young', count(*) filter (where type <> 0 and coalesce(ivl, 0) < 21)))
      from public.cards where user_id = p_uid and not deleted);
  end if;

  if 'hours' = any(p_fields) then
    r := r || (
      with log as (
        select to_timestamp(id / 1000.0) at time zone v_tz as at
        from public.revlog where user_id = p_uid and not deleted and ease > 0
          and id > extract(epoch from now() - make_interval(days => p_days + 1)) * 1000
      ),
      win as (select at, (at - make_interval(hours => v_roll))::date as d from log)
      select jsonb_build_object('hours', jsonb_build_object(
        'hour', (select jsonb_agg((select count(*) from win where d >= v_from and extract(hour from at) = h) order by h)
                 from generate_series(0, 23) h),
        'weekday', (select jsonb_agg((select count(*) from win where d >= v_from and extract(isodow from d) = w) order by w)
                    from generate_series(1, 7) w))));
  end if;

  if 'decks' = any(p_fields) or 'exams' = any(p_fields) then
    r := r || (
      with archived as (
        select jsonb_array_elements_text(val)::bigint as id from public.config
        where user_id = p_uid and key = 'muisti.archived' and not deleted and jsonb_typeof(val) = 'array'
      ),
      dk as materialized (
        select d.id, d.data ->> 'name' as name,
               substring(c.val ->> d.id::text from '^#[0-9a-fA-F]{6}$') as color  -- it lands in a friend's CSS
        from public.decks d
        left join public.config c on c.user_id = p_uid and c.key = 'betteranki.colors' and not c.deleted
        where d.user_id = p_uid and not d.deleted and coalesce(d.data ->> 'dyn', '0') = '0'
      ),
      private as materialized (select name from dk where id = any(v_hidden) or id in (select id from archived)),
      vis as materialized (
        select * from dk where not exists (
          select 1 from private p where dk.name = p.name or starts_with(dk.name, p.name || '::'))
      ),
      own as materialized (
        select coalesce(nullif(odid, 0), did) as did, count(*) as cards, count(*) filter (where type <> 0) as learned,
               count(*) filter (where type <> 0 and ivl >= 21) as mature
        from public.cards where user_id = p_uid and not deleted group by 1
      ),
      log as materialized (
        select coalesce(nullif(c.odid, 0), c.did) as did, count(*) as reviews, sum(l.time) / 60000.0 as minutes
        from public.revlog l join public.cards c on c.user_id = l.user_id and c.id = l.cid
        where l.user_id = p_uid and not l.deleted and l.ease > 0
          and l.id > extract(epoch from now() - make_interval(days => p_days + 1)) * 1000
          and ((to_timestamp(l.id / 1000.0) at time zone v_tz) - make_interval(hours => v_roll))::date >= v_from
        group by 1
      ),
      sums as (  -- a deck counts its visible subdecks, like everywhere in the app
        select p.id, p.name, p.color, sum(o.cards) as cards, sum(o.learned) as learned, sum(o.mature) as mature,
               coalesce(sum(l.reviews), 0) as reviews, round(coalesce(sum(l.minutes), 0)) as minutes
        from vis p join vis k on k.name = p.name or starts_with(k.name, p.name || '::')
        left join own o on o.did = k.id left join log l on l.did = k.id
        group by p.id, p.name, p.color
      ),
      ex as (
        select v.name, (e.value)::date as day
        from public.config c, jsonb_each_text(c.val) e join vis v on v.id = e.key::bigint
        where c.user_id = p_uid and c.key = 'betteranki.exams' and not c.deleted and (e.value)::date >= v_today
          and exists (select 1 from public.config f where f.user_id = p_uid and f.key = 'betteranki.features'
                      and not f.deleted and f.val -> 'exams' = 'true'::jsonb)
      )
      select case when 'decks' = any(p_fields) then jsonb_build_object('decks', coalesce((
               select jsonb_agg(to_jsonb(s) - 'id' || jsonb_build_object('hue', s.id % 7) order by s.name)
               from sums s where s.cards > 0), '[]')) else '{}' end
          || case when 'exams' = any(p_fields) then jsonb_build_object('exams', coalesce((
               select jsonb_agg(jsonb_build_object('name', name, 'date', day, 'days', day - v_today) order by day)
               from ex), '[]')) else '{}' end);
  end if;
  return r;
end $$;

-- ---------- what the apps call ----------

-- Everything the page "Freunde" lists. `me` and each friend carry eight weeks of activity.
create function public.friends_state() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := public.friends_me();
begin
  return jsonb_build_object(
    'profile', (select jsonb_build_object('name', name, 'shares', shares, 'hidden_decks', hidden_decks)
                from public.friend_profiles where user_id = me),
    'me', (select public.friends_stats(me, 56, '{activity}') from public.friend_profiles where user_id = me),
    'invites', coalesce((select jsonb_agg(jsonb_build_object('id', id, 'expires', expires) order by expires)
                         from public.friend_invites where user_id = me and expires > now()), '[]'),
    'friends', coalesce((
      select jsonb_agg(jsonb_build_object('id', f.id, 'name', p.name, 'since', f.created,
          'muted', case when f.a = me then f.a_mute else f.b_mute end,
          'online', 'online' = any(m.fields) and coalesce(p.seen > now() - interval '130 seconds', false))
        || case when 'activity' = any(m.fields) then public.friends_stats(p.user_id, 56, '{activity}') else '{}' end
        order by lower(p.name), f.id)
      from public.friendships f
      join public.friend_profiles p on p.user_id = case when f.a = me then f.b else f.a end
      cross join lateral (select public.friends_mutual(f) as fields) m
      where me in (f.a, f.b)), '[]'),
    'incoming', coalesce((
      select jsonb_agg(jsonb_build_object('id', s.id, 'from', p.name, 'name', s.name, 'cards', s.cards, 'created', s.created)
        order by s.created desc)
      from public.deck_sends s join public.friend_profiles p on p.user_id = s.sender
      where s.recipient = me and s.status = 'new'), '[]'));
end $$;

-- Name and visibility. Saving it for the first time is the consent: before that nothing is shared and nobody can connect.
create function public.friends_save_profile(p_name text, p_shares jsonb, p_hidden bigint[] default '{}') returns void
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := public.friends_me();
  v_name text := btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:][:space:]]+', ' ', 'g'));
  v_shares jsonb;
begin
  if char_length(v_name) not between 1 and 40 then raise exception 'Bitte gib einen Namen mit höchstens 40 Zeichen ein.'; end if;
  select jsonb_object_agg(k, coalesce(p_shares -> k = 'true'::jsonb, false)) into v_shares
    from unnest(array['online', 'activity', 'time', 'retention', 'cards', 'hours', 'decks', 'sent', 'exams']) k;
  insert into public.friend_profiles (user_id, name, shares, hidden_decks) values (me, v_name, v_shares, coalesce(p_hidden, '{}'))
    on conflict (user_id) do update set name = excluded.name, shares = excluded.shares, hidden_decks = excluded.hidden_decks,
      seen = case when excluded.shares -> 'online' = 'true'::jsonb then public.friend_profiles.seen end;
end $$;

-- Sign of life, about once a minute while the app is visible. Returns who is online and how many decks are waiting.
create function public.friends_ping(p_tz text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := public.friends_me();
begin
  perform now() at time zone p_tz;  -- an unknown zone fails here, not later in a friend's statistics
  update public.friend_profiles set tz = p_tz, seen = case when 'online' = any(public.friends_shares(me)) then now() end
    where user_id = me;
  return jsonb_build_object(
    'online', coalesce((select jsonb_agg(f.id) from public.friendships f
      join public.friend_profiles p on p.user_id = case when f.a = me then f.b else f.a end
      where me in (f.a, f.b) and p.seen > now() - interval '130 seconds' and 'online' = any(public.friends_mutual(f))), '[]'),
    'incoming', (select count(*) from public.deck_sends where recipient = me and status = 'new'));
end $$;

create function public.friends_invite() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := public.friends_me();
  v_code text; v_id uuid; v_expires timestamptz;
begin
  if not exists (select 1 from public.friend_profiles where user_id = me) then raise exception 'Bitte leg zuerst deinen Namen fest.'; end if;
  delete from public.friend_invites where user_id = me and expires <= now();
  if (select count(*) from public.friend_invites where user_id = me) >= 10 then
    raise exception 'Du hast schon 10 offene Einladungen. Zieh erst eine zurück.';
  end if;
  -- 12 of 32 characters without look-alikes (I, O, 0, 1)
  select string_agg(substr('23456789ABCDEFGHJKLMNPQRSTUVWXYZ', (get_byte(b, i) & 31) + 1, 1), '' order by i) into v_code
    from (select extensions.gen_random_bytes(12) as b) x, generate_series(0, 11) i;
  insert into public.friend_invites (hash, user_id) values (sha256(convert_to(v_code, 'UTF8')), me)
    returning id, expires into v_id, v_expires;
  return jsonb_build_object('id', v_id, 'code', v_code, 'expires', v_expires);
end $$;

create function public.friends_revoke_invite(p_id uuid) returns void
language sql security definer set search_path = '' as $$
  delete from public.friend_invites where id = p_id and user_id = public.friends_me()
$$;

create function public.friends_hash(p_code text) returns bytea
language sql immutable set search_path = '' as $$
  select sha256(convert_to(regexp_replace(upper(coalesce(p_code, '')), '[^A-Z0-9]', '', 'g'), 'UTF8'))
$$;

-- Who is inviting? Wrong, used, withdrawn and expired codes all get the same answer.
create function public.friends_peek(p_code text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := public.friends_me(); r jsonb;
begin
  select jsonb_build_object('name', p.name, 'own', i.user_id = me, 'connected', exists (
      select 1 from public.friendships where a = least(me, i.user_id) and b = greatest(me, i.user_id))) into r
    from public.friend_invites i join public.friend_profiles p on p.user_id = i.user_id
    where i.hash = public.friends_hash(p_code) and i.expires > now();
  if r is null then raise exception 'Diese Einladung gilt nicht mehr. Bitte um eine neue.'; end if;
  return r;
end $$;

create function public.friends_accept(p_code text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare me uuid := public.friends_me(); v_other uuid; v_id uuid;
begin
  if not exists (select 1 from public.friend_profiles where user_id = me) then raise exception 'Bitte leg zuerst deinen Namen fest.'; end if;
  -- the delete makes it one-time, also when two people open the link at the same moment
  delete from public.friend_invites where hash = public.friends_hash(p_code) and expires > now() and user_id <> me
    returning user_id into v_other;
  if v_other is null then raise exception 'Diese Einladung gilt nicht mehr. Bitte um eine neue.'; end if;
  insert into public.friendships (a, b) values (least(me, v_other), greatest(me, v_other))
    on conflict (a, b) do update set a = excluded.a returning id into v_id;
  return v_id;
end $$;

create function public.friends_remove(p_id uuid) returns void
language sql security definer set search_path = '' as $$
  delete from public.friendships where id = p_id and public.friends_me() in (a, b)
$$;

create function public.friends_mute(p_id uuid, p_mute boolean) returns void
language sql security definer set search_path = '' as $$
  update public.friendships set a_mute = case when a = public.friends_me() then p_mute else a_mute end,
                                b_mute = case when b = public.friends_me() then p_mute else b_mute end
  where id = p_id and public.friends_me() in (a, b)
$$;

-- Both people side by side, only what both share. Without p_id: a preview of what friends see of oneself.
create function public.friends_compare(p_id uuid, p_days int) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  me uuid := public.friends_me();
  f public.friendships; v_other uuid; v_fields text[]; r jsonb;
begin
  if p_days not in (7, 30, 365) then raise exception 'p_days: 7, 30, 365'; end if;
  if p_id is null then
    v_fields := public.friends_shares(me);
    return jsonb_build_object('fields', to_jsonb(v_fields), 'them', public.friends_stats(me, p_days, v_fields));
  end if;
  f := public.friends_get(p_id);
  v_other := case when f.a = me then f.b else f.a end;
  v_fields := public.friends_mutual(f);
  r := jsonb_build_object('fields', to_jsonb(v_fields),
    'me', public.friends_stats(me, p_days, v_fields), 'them', public.friends_stats(v_other, p_days, v_fields));
  if 'sent' = any(v_fields) then  -- accepted decks: progress on the cards of the notes both still have
    r := r || jsonb_build_object('sent', coalesce((
      select jsonb_agg(jsonb_build_object('name', s.name, 'by_me', s.sender = me, 'me', x.mine, 'them', x.theirs) order by s.created desc)
      from public.deck_sends s cross join lateral (
        with n as (select user_id, id, guid from public.notes where user_id in (me, v_other) and not deleted and guid = any(s.guids)),
        both_ as (select guid from n group by guid having count(distinct user_id) = 2),
        c as (select n.user_id, count(*) as cards, count(*) filter (where c.type <> 0) as learned,
                     count(*) filter (where c.type <> 0 and c.ivl >= 21) as mature
              from n join both_ using (guid) join public.cards c on c.user_id = n.user_id and c.nid = n.id and not c.deleted
              group by n.user_id)
        select (select to_jsonb(c) - 'user_id' from c where user_id = me) as mine,
               (select to_jsonb(c) - 'user_id' from c where user_id = v_other) as theirs) x
      where s.friendship_id = f.id and s.status = 'accepted' and x.mine is not null and x.theirs is not null), '[]'));
  end if;
  return r;
end $$;

-- ---------- sending decks ----------

-- 1. announce it, 2. upload <id>.apkg to the bucket "shares", 3. friends_sent makes it visible to the friend
create function public.friends_send(p_id uuid, p_name text, p_cards int, p_guids text[]) returns uuid
language plpgsql security definer set search_path = '' as $$
declare me uuid := public.friends_me(); f public.friendships := public.friends_get(p_id); v_id uuid;
begin
  if coalesce(cardinality(p_guids), 0) = 0 then raise exception 'Dieser Stapel hat keine Karten.'; end if;
  if cardinality(p_guids) > 100000 then raise exception 'Dieser Stapel ist zu groß zum Verschicken.'; end if;
  if (select count(*) from public.deck_sends where sender = me and friendship_id = f.id
      and (status = 'new' or status = 'uploading' and created > now() - interval '1 hour')) >= 20 then
    raise exception 'Es warten schon 20 Stapel auf eine Antwort.';
  end if;
  insert into public.deck_sends (friendship_id, sender, recipient, name, cards, guids)
    values (f.id, me, case when f.a = me then f.b else f.a end, left(p_name, 200), p_cards, p_guids) returning id into v_id;
  return v_id;
end $$;

create function public.friends_sent(p_send uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.deck_sends set status = 'new' where id = p_send and sender = public.friends_me() and status = 'uploading'
    and exists (select 1 from storage.objects where bucket_id = 'shares' and name = p_send || '.apkg');
  if not found then raise exception 'Der Stapel konnte nicht hochgeladen werden.'; end if;
end $$;

create function public.friends_answer_deck(p_send uuid, p_accept boolean) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.deck_sends set status = case when p_accept then 'accepted' else 'declined' end
    where id = p_send and recipient = public.friends_me() and status = 'new';
  if not found then raise exception 'Diesen Stapel gibt es nicht mehr.'; end if;
end $$;

-- the caller's part in a sent file: 'sender' while uploading, 'recipient' once it arrived
create function public.friends_file_role(p_name text) returns text
language sql stable security definer set search_path = '' as $$
  select case when sender = auth.uid() and status = 'uploading' then 'sender'
              when recipient = auth.uid() and status <> 'uploading' then 'recipient' end
  from public.deck_sends
  where id::text || '.apkg' = p_name and not public.muisti_limited_client(auth.jwt() ->> 'client_id')
$$;

insert into storage.buckets (id, name, public, file_size_limit) values ('shares', 'shares', false, 52428800);
create policy shares_send on storage.objects for insert to authenticated
  with check (bucket_id = 'shares' and public.friends_file_role(name) = 'sender');
create policy shares_read on storage.objects for select to authenticated
  using (bucket_id = 'shares' and public.friends_file_role(name) in ('sender', 'recipient'));
create policy shares_drop on storage.objects for delete to authenticated
  using (bucket_id = 'shares' and public.friends_file_role(name) = 'recipient');

do $$
declare f regprocedure;
begin
  for f in select p.oid::regprocedure from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname like 'friends\_%' loop
    execute format('revoke execute on function %s from public, anon, authenticated', f);
  end loop;
  for f in select p.oid::regprocedure from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname in ('friends_state', 'friends_save_profile', 'friends_ping', 'friends_invite',
             'friends_revoke_invite', 'friends_peek', 'friends_accept', 'friends_remove', 'friends_mute', 'friends_compare',
             'friends_send', 'friends_sent', 'friends_answer_deck', 'friends_file_role') loop
    execute format('grant execute on function %s to authenticated', f);
  end loop;
end $$;
