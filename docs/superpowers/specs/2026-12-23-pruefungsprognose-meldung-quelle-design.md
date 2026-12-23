# Prüfungsprognose, „Karte ist schlecht“, Quelle

Drei unabhängige Funktionen, gebaut und ausgeliefert in dieser Reihenfolge. Freigegeben am 23.12.2026.

**Warum:** Muisti plant, wie viel gelernt wird, sagt aber nicht, ob es für die Prüfung reicht. Schlechte Karten fallen
beim Lernen auf, die Verbesserung passiert später mit Claude. Und wer eine Karte prüfen will, muss wissen, woher sie kommt.

**Rahmen:** Anki-Kompatibilität bleibt (keine geänderten Notiztypen, keine neuen Tabellen). Desktop und Web. Jede
Oberfläche bei Desktop-Breite und 390 px geprüft. DESIGN.md gilt: Farbe nur für Daten, keine Kacheln.

## 1. Prognose auf der Prüfungsseite

Aussage: „Wenn du heute aufhörst, sitzen am Prüfungstag noch X % der gelernten Karten.“

- `core.exam_forecast()` je künftiger Prüfung: Mittel der Abrufbarkeit aller gelernten, nicht ausgesetzten Karten am
  Prüfungstag. Der Gedächtniswert kommt aus Ankis `compute_memory_state` (aus dem Verlauf, geht auch ohne FSRS).
- Darunter höchstens zwei schwächste Themen (Tag oder Unterstapel, ab 5 gelernten Karten, unter dem Schnitt der Prüfung).
- „Wiederholen (n)“: die bis zu 30 schwächsten Karten des Themas als temporärer Stapel **mit** Neuplanung, wie beim
  Vorlernen. Nicht „Üben“: das lässt den Plan unverändert, die Prognose würde sich nicht bewegen.
- Neue Karten stehen schon in der Zeile darüber („66 neue Karten übrig“) und zählen nicht in die Prozentzahl.
- Web: rechnet der Worker; offline fehlt die Prognose, der Rest der Seite bleibt.
- Aussehen: gleiche Balken wie bei den Schwachstellen in der Statistik (gemeinsame Komponente `Meter.svelte`).

## 2. „Karte ist schlecht“

- Taste `X` beim Lernen, auf dem Handy im Menü „Mehr“; dann ein Grund: unklar, zu viel auf einmal, falsch, doppelt.
- Gespeichert als Tag an der Notiz, nicht als Flagge (Flaggen haben schon eigene Bedeutungen).
- MCP-Ablauf „Gemeldete Karten verbessern“: alt und neu zeigen, nach dem OK ändern, dann den Tag entfernen.

## 3. Quelle

- Eine Zeile unter der aufgedeckten Antwort („Skript DB2, S. 42“), im Editor änderbar, von Claude beim Erstellen gesetzt.
- Gespeichert als Tag. Reiner Text, kein Link ins PDF. Alte Karten bleiben ohne Quelle.

Die Tags aus 2 und 3 zählen nirgends als Thema (Schwachstellen, Prognose).

## 4. Nachträge (23.12.2026)

- Browser: Filter „Als schlecht gemeldet“ (alle oder ein Grund) und „Meldung erledigt“ für die Auswahl.
- MCP-Ablauf „Quellen nachtragen“: Karten ohne Quelle mit einem Skript abgleichen, Vorschläge zeigen, nach dem OK eintragen.
- Nach dem Prüfungstag bietet die Prüfungsseite „Stapel archivieren“ an und nimmt die Prüfung aus der Liste; nicht, wenn
  ein Unterstapel noch eine Prüfung vor sich hat.

## Verworfen

- Prognose „wenn du im Plan bleibst“: setzt tägliches Lernen voraus, wirkt schnell zu optimistisch.
- Eigenes Feld für die Quelle: ändert jeden Notiztyp, erzwingt bei Anki einen vollen Sync.
- Flagge für schlechte Karten: Flaggen sind schon in Gebrauch.
