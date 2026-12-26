# Muisti

Anki-Klon für macOS und Windows mit ruhigem, modernem UI und MCP-Server für Claude.

> **Früher BetterAnki?** Muisti einmal neu laden und öffnen: Beim ersten Start zieht es Karten, Einstellungen und Sicherungen aus dem BetterAnki-Ordner um und stellt die Claude-Verbindung um. Die alte BetterAnki-App danach löschen.
Unter der Haube läuft Ankis offizieller Kern (`anki` von PyPI): gleiche Planung (SM-2/FSRS), gleiche Dateiformate (.apkg), gleiche Suchsyntax.

Deine Daten liegen lokal, standardmäßig hier (änderbar unter *Einstellungen → Daten → Speicherort*):
- macOS: `~/Library/Application Support/Muisti/`
- Windows: `%APPDATA%\Muisti\`

## Funktionen

- **Heute:** fällige Karten, Semesterstreifen (Lernverlauf + Prognose; Klick auf einen künftigen Tag lernt dessen Karten vor), Stapel mit Unterstapeln
- **Lernen:** Tastatur (Leertaste, 1–4), Bearbeiten, Rückgängig, Zurückstellen, Audio, Vorlesen (`{{tts de_DE:Feld}}`), Formeln (`\(…\)`, `\[…\]` mit KaTeX), Antwort eintippen (`{{type:Feld}}`)
- **Karte ist schlecht:** beim Lernen mit `X` und einem Grund melden (Tag `Meldung::…`), Claude arbeitet die Liste später ab; im Browser gibt es dafür einen Filter
- **Quelle:** woher eine Karte kommt („Skript, S. 42“, Tag `Quelle::…`), steht beim Lernen unter der Antwort; Claude trägt sie beim Erstellen ein
- **Hinzufügen / Browser:** Rich-Text-Felder, Lückentext, Bild-Verdeckung (Bereiche auf einem Bild aufziehen), Hinweis auf Dubletten, Suche mit Anki-Syntax, Filter nach Stapel und Status, Aussetzen, Markieren, Verschieben
- **Stapel-Optionen:** alle Optionen von Anki – Voreinstellungen, Tageslimits (auch nur für diesen Stapel / nur heute), Lernschritte, Lästlinge, Anzeigereihenfolge, Zurückstellen, Audio, Timer, Automatisch weiter, Leichte Tage, SM-2-Faktoren, **FSRS** inkl. Optimierung
- **Gefilterte Stapel:** Karten per Suche zum Pauken sammeln
- **Statistik:** was gerade sitzt (gesamt und pro Stapel), Zeitfresser-Karten zum direkten Bearbeiten, Wiederholungen, Prognose, Kartenzahlen, Intervalle, Tageszeit, Erinnerung mit Verlauf pro Woche, Antworttasten
- **Notiztypen:** Felder, Kartenvorlagen und CSS bearbeiten, mit Live-Vorschau
- **Von Anki umziehen:** erkennt Anki-Profile auf dem Rechner und übernimmt sie mit Lernstand und Medien (ersetzen oder hinzufügen); Anki bleibt unverändert
- **Einstellungen:** Sprache (Deutsch, English, Español), Kartenschrift, Wischgesten, Konto löschen, Ankis globale Einstellungen (Tageswechsel, Vorauslernen, Zeitlimit, Anzeige, Lastverteilung, Editor, Sicherungsintervalle), optionale AnkiWeb-Synchronisierung, automatische Sicherungen + Wiederherstellen, Export der ganzen Sammlung, Claude-Befehl zum Kopieren
- **Freunde** (Zusatzfunktion, braucht ein Muisti-Konto): mit einem einmaligen Einladungslink verbinden, Statistiken vergleichen (Wiederholungen, Lernzeit, Serie, Tageszeiten, Kartenzahl, Stapel, Prüfungen), sehen, wer online ist, und Stapel als Kopie verschicken. Niemand kann sehen oder suchen, wer ein Konto hat; was Freunde sehen, stellt man auf der Seite ein, und man sieht nur, was man selbst teilt
- **Import/Export:** `.apkg`, `.colpkg`, CSV (mit Vorschau, Stapel- und Spaltenwahl), auch per Drag & Drop ins Fenster

- **Eingang für Claude-Karten:** Karten, die Claude anlegt, warten ausgesetzt im Eingang, bis du sie übernimmst, bearbeitest oder verwirfst (abschaltbar)

**Zusatzfunktionen** (gibt es in Anki nicht, einzeln einschaltbar unter *Einstellungen → Extras*):

- **Prüfungstermine:** eigene Seite *Prüfungen*, Klausurdatum pro Stapel; die App rechnet aus, wie viele neue Karten pro Tag nötig sind (die letzten Tage bleiben fürs Wiederholen) und markiert die Prüfung im Zeitstrahl. Dazu eine Prognose: wie viel Prozent der gelernten Karten am Prüfungstag noch sitzen, wenn du heute aufhörst, und die schwächsten Themen zum Wiederholen. Nach dem Termin lässt sich der Stapel dort archivieren
- **Lernplan:** Dauer wählen und über alle Stapel lernen, nahe Prüfungen zuerst
- **Schwachstellen:** Themen und Stapel unter deinem Durchschnitt in der Statistik, mit „Üben“ für die vergessenen Karten
- **Tagesziel:** Karten oder Minuten pro Tag, die Heute-Seite zeigt den Fortschritt
- **Lern-Erinnerung:** an den gewählten Wochentagen zur gewählten Uhrzeit eine Mitteilung „12 Karten fällig“, dazu die Zahl als rotes Abzeichen am App-Symbol. Desktop: ein kleiner Hintergrund-Auftrag (macOS LaunchAgent `app.muisti.reminder`, Windows-Aufgabe „Muisti Erinnerung“) startet `Muisti --remind` und erinnert auch bei geschlossener App; das Abzeichen steht am Mac (ab macOS 14, Muisti im Dock angeheftet) auch bei geschlossener App und wird alle 30 Minuten aufgefrischt (LaunchAgent `app.muisti.badge`, `Muisti --badge`), unter Windows an der Taskleiste, solange Muisti läuft. Web: Web Push vom Server (`web-api/reminders.py`), auch bei geschlossener App; auf iPhone/iPad nur als Home-Bildschirm-App (iOS 16.4+)

Noch nicht: Add-ons.

## Starten (Entwicklung)

```sh
brew install uv            # einmalig (Windows: winget install astral-sh.uv)
cd ui && npm install && npm run build && cd ..
uv run muisti
```

## App bauen

```sh
uv run python build.py     # -> dist/Muisti.app (Mac) bzw. dist/Muisti/Muisti.exe (Windows)
```
PyInstaller baut nur für das System, auf dem es läuft. Die Windows-Version entsteht auf einem Windows-PC oder über GitHub Actions (`.github/workflows/build.yml`).

## Updates ausrollen

1. Version in `src/muisti/__init__.py` und `pyproject.toml` erhöhen (z. B. `0.3.0`), committen.
2. `git tag v0.3.0 && git push --tags`
3. GitHub Actions baut Mac und Windows und veröffentlicht ein Release mit `Muisti-macOS.zip` und `Muisti-Windows.zip`.
4. Installierte Apps sehen beim Start „Version 0.3.0 ist da“, ein Klick lädt, ersetzt und startet die App neu. Karten liegen getrennt und bleiben unberührt.

Das Release muss ohne Anmeldung abrufbar sein, das Repo also öffentlich.
Erste Installation bei Freunden (App ist nicht signiert): Mac – App einmal öffnen, dann *Systemeinstellungen → Datenschutz & Sicherheit → Trotzdem öffnen* (nur Apple-Silicon-Macs, der CI-Build ist arm64); Windows – „Weitere Informationen“ → *Trotzdem ausführen*. Updates danach brauchen das nicht mehr.

## Webapp & Muisti-Konto

Muisti gibt es auch im Browser (app.muisti.de, eigener Server), mit Konto (Supabase Auth). Die Karten liegen dann zusätzlich online, Zeile für Zeile wie in Ankis Datenbank (`supabase/migrations/`), jede Person sieht nur ihre eigenen (RLS).

- **Desktop:** *Einstellungen → Konto* anmelden. Muisti gleicht beim Start, alle 5 Minuten und beim Beenden ab. Ankis Regel: Die neuere Änderung gewinnt, gelöschte Karten verschwinden überall, Wiederholungen werden zusammengeführt. AnkiWeb-Sync und Muisti-Konto schließen sich aus.
- **Web:** alles außer den reinen Desktop-Dingen (Sicherungen, Speicherort, AnkiWeb, Von Anki übernehmen; stattdessen .colpkg importieren). Lernen, Hinzufügen, Browser, Prüfungen und Lernplan laufen im Browser (FSRS über ts-fsrs bzw. SM-2, Limits auch übergeordneter Stapel, Geschwister zurückstellen). Was Ankis eigene Engine braucht – Statistik, Stapel-Optionen und FSRS-Optimierung, Notiztypen, gefilterte Stapel, Vorlernen/Üben, Import/Export, die volle Suche (ODER, Klammern, Feldsuche) – erledigt der **Worker** (`web-api/worker.py`, läuft dauerhaft auf dem Server): Er führt `core.py` selbst aus, auf einer Kopie der Sammlung, die er per Sync holt und zurückschreibt.
- **Handy & offline:** Die Webapp lässt sich auf den Home-Bildschirm legen (PWA, `ui/public/sw.js`) und startet nach dem ersten Besuch auch ohne Netz: Lernen und Hinzufügen gehen weiter, Antworten werden nachgereicht, sobald wieder Netz da ist. Bilder und alles, was der Worker erledigt, brauchen Netz. Beim Lernen: Tippen deckt auf, nach links wischen = Nochmal, nach rechts = Gut.
- Entwicklung: `cd ui && npm run build:web && npx vite preview --mode web --outDir dist-web`, dazu den Worker mit `PYTHONPATH=src uv run python web-api/dev.py` (Supabase-Projekt steht in `ui/.env.web`).

**Updates:** Der Tag `v<version>` (siehe *Updates ausrollen*) baut auch die Webapp und spielt sie per `web-api/deploy.sh` auf den Server; offene Tabs zeigen dann „Aktualisieren“. Einmalig nötig:
1. Server (Debian, Caddy im Docker neben n8n): User `muisti` mit `/srv/muisti/{web,api,data}` und uv-venv `venv` (Python 3.12), Dienst `web-api/muisti.service`, Block aus `web-api/Caddyfile` im Caddyfile des Servers, `/srv/muisti/web` in den Caddy-Container gemountet, UFW lässt das Caddy-Netz auf 172.17.0.1:4322–4323. GitHub-Secret `MUISTI_DEPLOY_KEY` (privater SSH-Schlüssel, dessen Gegenstück in `~muisti/.ssh/authorized_keys` steht).
2. Supabase → Authentication → URL Configuration: *Site URL* = Adresse der Webapp (für Bestätigungs- und Passwort-Mails).
3. Für Claude im Web: Supabase → Authentication → OAuth Server einschalten, *Authorization Path* `/oauth/consent`, *Dynamic Client Registration* an.
4. Für die Erinnerung im Web (Web Push): einmal ein VAPID-Schlüsselpaar erzeugen (`npx web-push generate-vapid-keys`). Den öffentlichen Schlüssel als `VITE_VAPID_PUBLIC_KEY` in `ui/.env.web` eintragen (darf ins Repo). Auf dem Server `/srv/muisti/secrets.env` anlegen (Besitzer `muisti`, `chmod 600`, wird von `muisti.service` gelesen):
   ```
   SUPABASE_SERVICE_KEY=<Supabase → Project Settings → API Keys → secret key>
   VAPID_PRIVATE_KEY=<privater VAPID-Schlüssel>
   VAPID_SUBJECT=mailto:<Kontaktadresse>
   ```
   Fehlt die Datei, läuft alles wie bisher, nur ohne Erinnerung im Web. Der Service-Key bleibt auf dem Server: Er liest die Push-Abos und zählt per `muisti_due_count` die fälligen Karten.
5. Optional: Secrets `MUISTI_TEST_EMAIL`/`MUISTI_TEST_PASSWORD` (ein bestätigtes Testkonto), dann läuft `tests/test_cloud.py` auch in CI. Achtung: der Test leert die Online-Daten dieses Kontos.

Datenbank-Änderungen kommen als neue Datei nach `supabase/migrations/` und werden vor dem Tag eingespielt (`supabase db push`). Nur ergänzen, nichts umbenennen: ältere Apps synchronisieren weiter. Geht es nicht anders, `sync_state.schema` erhöhen, dann bitten ältere Apps um ein Update statt zu synchronisieren.

### Freunde

Alles läuft über die Funktionen `friends_*` in `supabase/migrations/20261226000000_friends.sql`; die Tabellen selbst sind für die Apps gesperrt. Nach außen gehen nur der Anzeigename und die ID der Verbindung, nie E-Mail oder Konto-ID. `friends_mutual` legt fest, was zwei Leute voneinander sehen: nur Werte, die beide teilen, solange die Zusatzfunktion bei beiden an ist. Einladungscodes liegen nur als Hash in der Datenbank. Verschickte Stapel liegen als `.apkg` im privaten Bucket `shares`, bis sie angenommen oder abgelehnt sind, höchstens 30 Tage; `web-api/reminders.py` räumt stündlich auf (braucht `SUPABASE_SERVICE_KEY`).

Test mit drei Konten, nur gegen ein lokales Supabase (Docker): `supabase start`, dann `MUISTI_LOCAL_URL=http://127.0.0.1:54321 MUISTI_LOCAL_KEY=<publishable key> uv run python tests/test_friends.py` (ebenso `tests/test_delete_account.py`).

## Website

Die Download-Seite liegt komplett in `site/` (statisches HTML, kein Build) und hat mit der App nichts zu tun. `.github/workflows/pages.yml` veröffentlicht sie auf GitHub Pages, sobald sich etwas in `site/` ändert.
Einmalig im Repo: *Settings → Pages → Source: GitHub Actions*. Die Download-Buttons zeigen immer auf das neueste Release.

## Claude anbinden (MCP)

In der App: **Einstellungen → Claude verbinden → Verbinden** (für Claude Desktop und/oder Claude Code). Das war's; Claude Desktop danach einmal neu starten. Verschiebst du die App später, trägt sie den neuen Pfad beim nächsten Start selbst nach.

Läuft die App, schreibt Claude direkt in die offene Sammlung (neue Karten erscheinen sofort im Eingang). Ist sie geschlossen, öffnet der MCP-Server die Sammlung selbst.

Tools: `list_decks`, `create_deck`, `rename_deck`, `list_note_types`, `add_notes` (lehnt Dubletten ab), `add_media`, `current_card`, `search_cards`, `get_note`, `update_note`, `delete_notes`, `suspend_cards`, `flag_cards`, `card_info`, `collection_stats`, `review_statistics`, `create_filtered_deck`, `import_file`, `export_deck`, `list_inbox`, `difficult_cards`, `reported_notes`, `resolve_reports`, `notes_without_source`, `set_sources`, `weak_spots`, `exam_plan`.

Fertige Abläufe (MCP-Prompts): **Karten aus Material erstellen** (Skript, PDF oder Text → Karten, ohne Dubletten) und **Schwierige Karten verbessern** (oft vergessene Karten analysieren und nach deinem OK umformulieren) und **Gemeldete Karten verbessern** (Karten, die du beim Lernen mit `X` gemeldet hast). **Quellen nachtragen** gleicht vorhandene Karten mit einem Skript ab und trägt nach deinem OK die Fundstellen ein.

Für andere MCP-Clients steht der Startbefehl unter *Einstellungen → Claude verbinden → Andere MCP-Clients*.

**Online (claude.ai, Claude-App auf dem Handy):** In Claude unter *Einstellungen → Konnektoren* einen eigenen Konnektor mit `https://app.muisti.de/mcp` hinzufügen, mit dem Muisti-Konto anmelden, „Zulassen“. Das ist `web-api/connector.py`: dieselben Tools über den Worker, ohne die, die lokale Dateien brauchen (`current_card`, `import_file`, `export_deck`; `add_media` nur per URL oder Base64). Anmeldung über Supabase Auth als OAuth-2.1-Server, Zustimmungsseite `/oauth/consent`. Nutze in einem Claude nur eine der beiden Verbindungen: lokal ist die Sammlung auf dem Laptop, online das Konto; dazwischen liegt der Sync (bis zu 5 Minuten).

## Andere Apps anbinden (Lernstand lesen)

Fremde Apps (z. B. eine Gamification-App) lesen den Lernstand eines Nutzers, nachdem er zugestimmt hat, über denselben OAuth-2.1-Server wie Claude. Sie sehen **keine Tabelle** und **keine Kartentexte** und können nichts ändern. Sie bekommen nur `muisti_progress` (`supabase/migrations/20261209000000_progress_api.sql`).

**App freischalten (einmalig, Muisti-Seite):**
1. OAuth-Client anlegen: Supabase → Authentication → OAuth Server → *Add client* (Name, Redirect-URIs der App, öffentlich mit PKCE oder vertraulich mit Secret), oder per `POST /auth/v1/admin/oauth/clients` mit dem Secret Key.
2. Die `client_id` einschränken. **Ohne diesen Schritt hat die App vollen Lese- und Schreibzugriff:**
   `insert into public.oauth_limited_clients values ('<client_id>', '<Name>');`

**In der App:**
- Anmelden: Authorization Code mit PKCE über `https://zxrlbjtokqbxnbozelsp.supabase.co/auth/v1/oauth/authorize?response_type=code&client_id=…&redirect_uri=…&state=…&code_challenge=…&code_challenge_method=S256`. Der Nutzer stimmt auf `app.muisti.de/oauth/consent` zu. Den Token-Endpunkt und alles Weitere nennt `…/auth/v1/.well-known/oauth-authorization-server`. Das Access-Token läuft nach etwa einer Stunde ab, die App erneuert es mit dem Refresh-Token.
- Abrufen:
  ```sh
  curl -X POST https://zxrlbjtokqbxnbozelsp.supabase.co/rest/v1/rpc/muisti_progress \
    -H "apikey: sb_publishable_m9iTnduMJWje6cwY8RMutw_X_WthQxW" -H "Authorization: Bearer <access token>" \
    -H "Content-Type: application/json" -d '{"p_since": 0, "p_tz": "Europe/Berlin"}'
  ```
  Antwort:
  ```json
  { "user": "<uuid>",
    "totals": { "cards": 262, "mature": 40, "reviews": 20508, "first_review": 1676583686911, "due_today": 16, "day_start": 1796875200 },
    "reviews": [{ "id": 1676583686911, "cid": 1676580802434, "ease": 3, "ivl": 4, "type": 1, "ms": 5400, "deck": "Mathe" }],
    "next_since": 1676583686911 }
  ```
  - `reviews`: höchstens 1000 pro Aufruf, die ältesten zuerst. `id` ist der Zeitpunkt in Millisekunden (UTC).
  - `ease` ist die Bewertung: 1 Nochmal, 2 Schwer, 3 Gut, 4 Einfach.
  - `type`: 0 Lernen, 1 Wiederholung, 2 Neu lernen, 3 gefilterter Stapel, 4 manuell verschoben (zählt nicht als Lernen).
  - `cid`: ID der Karte (ohne Inhalt). `ivl`: neues Intervall wie in Ankis Revlog. Positiv sind Tage bis zur nächsten Wiederholung, die Karte ist dann für heute fertig. Negativ sind Sekunden bis zum nächsten Lernschritt, die Karte kommt also heute wieder. 0 nur bei Typ 3 und 4.
  - `deck` ist der oberste Stapel.
  - `mature`: Karten mit einem Abstand von mindestens 21 Tagen.
  - `due_today`: heute fällige Karten, dieselbe Zählung wie die Zahl am App-Symbol (mit Stapel-Limits und Prüfungstempo; Zwischenebenen von Unterstapeln nur angenähert). Der Lerntag hängt von `p_tz` ab (IANA-Zeitzone des Nutzers, Standard `Europe/Berlin`). Eine ungültige Zone ergibt einen Fehler.
  - `day_start`: Beginn des aktuellen Lerntags (Unix-Sekunden), mit dem Tageswechsel des Nutzers (nicht für alle 4 Uhr) in `p_tz`. Ändert er sich, hat ein neuer Tag begonnen. Heutige Wiederholungen sind die mit `id >= day_start * 1000`.
  - **Nachholen ohne doppelt zu zählen:** `next_since` speichern und beim nächsten Mal als `p_since` schicken. Wiederholen, bis `reviews` leer ist.
  - Wiederholungen, die auf dem Desktop gemacht werden, erscheinen erst nach dessen Sync: beim Start, dann alle 5 Minuten, nie während einer Lernsitzung, offline erst beim nächsten Online-Sync. Weil `id` der Zeitpunkt auf dem Gerät ist, kann eine spät synchronisierte Wiederholung unter einem schon gelieferten `next_since` liegen und wird dann übersprungen. Die App sollte `id` als eindeutigen Schlüssel nutzen, damit nichts doppelt zählt.

## Tastatur

Unter Windows `Strg` statt `⌘`.

- **Heute:** `Leertaste` lernen, `A` hinzufügen
- **Lernen:** `Leertaste`/`↵` aufdecken, danach Gut · `1–4` bewerten · `E` bearbeiten · `X` Karte ist schlecht · `-` zurückstellen · `@` Karte aussetzen · `!` Notiz aussetzen · `A` automatisch weiter · `⌘Z` rückgängig · `Esc` zurück
- **Editor:** `⌘↵` speichern · `⌘⇧C` Lückentext · `⌘V` Bild einfügen · `Esc` abbrechen
- **Bild-Verdeckung:** Bereich auswählen, `⌫` löscht ihn
- **Browser:** `⌘A` alle auswählen · `⌘`+Klick mehrere auswählen

## Test

```sh
for t in tests/test_*.py; do uv run python $t || break; done   # test_cloud.py braucht MUISTI_TEST_EMAIL/-PASSWORD
cd ui && npm run check && npm test
```

Lizenz: AGPL-3.0 (wie Anki).
