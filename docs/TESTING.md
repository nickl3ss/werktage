# TESTING — Werktage

> Manuelles Prüfprotokoll (TST-13). Automatischer Teil: `bin/check`. Hier steht nur, was eine Maschine nicht prüfen kann: Sichtprüfung im Dashboard, Companion-App, Handy-Breite, Optionen-Dialoge in Home Assistant. Bei jeder nutzersichtbaren Änderung im selben Commit aktualisieren (Schritt D4). Nach bestätigtem Test wandern die Schritte in die Regressionssuite (`docs(testing): Abschnitt „Neu seit dem letzten Push“ nach bestätigtem Test geleert`).

Testumgebung: ein Home Assistant ≥ 2026.1 mit der installierten Version aus dem Tag (nie die Arbeitskopie), ein Handy mit der Companion-App, der Haushalt aus `tests/conftest.py` (Anna, Ben, Clara; Räume Bedroom, Nursery, Kitchen) oder ein eigener.

## Neu seit dem letzten Push

### N1 · Review 2026-10-20 — Anzeigename „Werktage“ (#6, P35)

| # | Schritt | Erwartet |
|---|---|---|
| N1-1 | HACS → Suche „Werktage“ | Eintrag heißt *Werktage*, Beschreibung aus `hacs.json` |
| N1-2 | *Einstellungen → Geräte & Dienste → Integration hinzufügen* | Eintrag *Werktage*, Icon sichtbar (nur `icon.png` im Paket, Logo aus dem Icon abgeleitet) |
| N1-3 | Bestehende Installation nach dem Update | Entitäts-IDs, Karten (`custom:werktags-*`) und Daten unverändert |

### N2 · Zielgrößen in der Kalenderkarte (UX-2)

| # | Schritt | Erwartet |
|---|---|---|
| N2-1 | Kalenderkarte am Handy (Breite ≤ 600 px, Listenansicht) | Datum-Schaltfläche und Kürzel-Schalter sind mit dem Daumen treffbar (≥ 24 px), Chip-✕ ebenso |
| N2-2 | Rasteransicht (Breite > 600 px) | Zellen nicht höher als zuvor, Schalter 32 px hoch |

### N3 · Kürzel zu lang im Optionen-Dialog (UX-1)

| # | Schritt | Erwartet |
|---|---|---|
| N3-1 | *Werktage → Konfigurieren → Bewohner hinzufügen oder ändern*, Kürzel „ABC“ | Fehltext „ein oder zwei Zeichen“ (DE) bzw. „one or two characters“ (EN), nicht „bereits vergeben“ |

### N4 · Statuszeile der Kalenderkarte

| # | Schritt | Erwartet |
|---|---|---|
| N4-1 | Kalenderkarte, Zeile unter der Legende | Nennt Quelle, „bekannt bis“ und den Zeitpunkt des letzten Abrufs |

### N5 · Schulferienquelle je Bewohner (#1)

| # | Schritt | Erwartet |
|---|---|---|
| N5-1 | Bewohnerkarte: bei einem Schüler *Schulferien wie* auf eine andere Region stellen, *Übernehmen* | Kalenderkarte markiert für diesen Schüler die Ferien der anderen Region; die übrigen Bewohner unverändert; Statuszeile unverändert (Quelle der Installation) |
| N5-2 | *Werktage → Konfigurieren → Bewohner*: Feld *Schulferien wie* zeigt Regionen des Landes und Kalender-Entitäten (nicht die eigenen Werktage-Kalender) | Auswahl wird gespeichert; Reparaturhinweise nennen die Quelle |
| N5-3 | Quelle wieder auf *wie die Installation* | Ferien folgen wieder der Installation; nach *Schulferien aktualisieren* verschwindet die Quelle aus `get_overview` → `status.sources` |

### N6 · Schulferien-Kalender am Haus (#14)

| # | Schritt | Erwartet |
|---|---|---|
| N6-1 | `calendar.<haus>_school_holidays` in der Kalender-Ansicht von Home Assistant | ganztägige Ereignisse mit den Ferien-Namen der Quelle der Installation |
| N6-2 | Quelle *keine* in den Einstellungen | Entität verschwindet nach dem Neuladen |

### N7 · Persönliche Kalender als Quelle freier Tage (#2)

| # | Schritt | Erwartet |
|---|---|---|
| N7-1 | Bewohnerkarte: *Freie Tage aus Kalender* auf einen eigenen Kalender stellen, Stichwort „Urlaub“, *Übernehmen* | Ganztägige Urlaubstermine erscheinen in der Kalenderkarte als frei mit gepunktetem Rand; Termine ohne Stichwort und Termine mit Uhrzeit nicht |
| N7-2 | Einen Kalendertag in der Kalenderkarte antippen | Tag wird zur Ausnahme (Werktag, gelber Rand); erneut antippen → wieder Kalendertag, keine Ausnahme gespeichert |
| N7-3 | Termin im Kalender verschieben, 30 s warten | Kalenderkarte folgt ohne Neuladen der Integration |
| N7-4 | Kalender-Integration stoppen, Tag abwarten | Tage bleiben wie zuletzt gelesen, Warnung im Protokoll, kein „unbekannt“ |
| N7-5 | *Werktage → Konfigurieren → Bewohner* ohne Kalenderfelder speichern | Kalender der Person entfernt |

### N8 · Export in einen geteilten Kalender (#3)

| # | Schritt | Erwartet |
|---|---|---|
| N8-1 | *Werktage → Konfigurieren → In einen Kalender exportieren*: CalDAV- oder lokalen Kalender wählen, 8 Wochen, alle, ohne Wochenenden | Nach dem Speichern erscheinen je Bewohner und freiem Tag Termine `<Name>: <Grund>` (Feiertage, Ferien, Ausnahmen) im Kalender, auch auf dem Handy |
| N8-2 | Einen Tag in der Kalenderkarte frei schalten, 10 s warten | Termin erscheint; zurück auf Standard → Termin verschwindet; fremde Termine bleiben |
| N8-3 | Schreibgeschützten Kalender wählen | Fehltext „kann keine Termine anlegen und löschen“; bei späterem Fehler Reparaturhinweis *Freie Tage konnten nicht exportiert werden* |
| N8-4 | Export abschalten (Kalender leeren) | Keine neuen Termine; bestehende bleiben (dokumentiert) |

### N9 · Fehltext der Schulferienquelle (hassfest)

| # | Schritt | Erwartet |
|---|---|---|
| N9-1 | `werktage.set_role` mit `school_holiday_source: moon:far` aufrufen | Fehltext nennt die erlaubten Formen mit ausgeschriebenen Beispielen (openholidays:DE-HE, calendar:calendar.schule), ohne spitze Klammern |

### N10 · Termintitel aus den Übersetzungen (#15, 0.3.1)

| # | Schritt | Erwartet |
|---|---|---|
| N10-1 | Systemsprache Deutsch, Export aktiv (N8-1); einen Tag als Ausnahme frei schalten, 10 s warten | Termin „‹Name›: Frei“; mit Wochenenden „‹Name›: Wochenende“; Feiertage und Ferien mit ihrem Namen — wie in 0.3.0 |
| N10-2 | Kalender *Freie Tage* eines Bewohners in der Kalender-Ansicht von Home Assistant | dieselben Titel („Frei“, „Wochenende“, Feiertagsnamen) |
| N10-3 | *Werktage → Konfigurieren → Einstellungen → Region und Wochenende*: zusätzlichen Feiertag ohne Namen eintragen (z. B. `2026-12-24`) | der Tag heißt „Feiertag“ (bis 0.3.0: „Holiday“) |
| N10-4 | *Werktage → Konfigurieren → Bewohner anlegen oder ändern*, Feld *Schulferien wie*; dann die Bewohnerkarte | erste Option heißt „Wie die Installation“ (Systemsprache Englisch: „As the installation“) |
| N10-5 | Nur Testinstanz: Systemsprache Französisch, Seite neu laden | Termintitel auf Englisch („Day off“, „Weekend“), keine Fehler im Protokoll |

### N11 · Coordinator aufgeteilt, Typen für Home Assistant 2026.10+ (#16, #26, 0.3.1)

Kein neues Verhalten; Gegenprobe, dass beim Umbau nichts verloren ging.

| # | Schritt | Erwartet |
|---|---|---|
| N11-1 | Nach dem Update auf 0.3.1 und Neustart: Eintrag *Werktage* | *geladen*, keine neuen Reparaturhinweise, kein `ERROR` von `custom_components.werktage` im Protokoll (Logger heißen jetzt auch `…werktage.calendars` und `…werktage.school_holidays`) |
| N11-2 | N7-1 bis N7-3 (persönliche Kalender) und N8-2 (Export) im Schnelldurchlauf | wie beschrieben |
| N11-3 | *Werktage → Schulferien aktualisieren*, dann Kalenderkarte | Statuszeile zeigt den neuen Abrufzeitpunkt |
| N11-4 | Auf einem Home Assistant ≥ 2026.10: Optionen-Dialog *Bewohner anlegen oder ändern* öffnen und speichern; `werktage.get_days` aufrufen | Formular erscheint, Speichern und Dienst funktionieren (Schemas laufen dort über `probatio`) |

### N12 · Einrichtung aus dem Marketplace ohne Neustart (#28, Home Assistant ≥ 2026.11)

N12-1 bis N12-4 nur auf einer **Testinstanz**: Auf dem Host des Eigentümers ist Werktage schon eingerichtet, und N12-4 braucht eine Installation aus HACS. N12-5 und N12-6 gehen auch beim nächsten Update auf dem Host. Automatisch abgedeckt: `tests/test_config_flow.py::test_setup_without_a_restart_like_the_marketplace`. Teilergebnis vom Host: „Protokoll je Issue“, #28.

| # | Schritt | Erwartet |
|---|---|---|
| N12-1 | Testinstanz 2026.11 ohne Werktage: *Einstellungen → Marketplace → Werktage → Install*, Warnung bestätigen | Einrichtungsdialog öffnet sich ohne Neustart; alle fünf Schritte gehen durch; die Anforderung `holidays` wird installiert |
| N12-2 | Ohne Neustart: Entitäten, Dienste, *Schulferien aktualisieren* | Sensoren und Kalender vorhanden, Dienste laufen, Schulferien abgerufen |
| N12-3 | Browser einmal neu laden, Karte *Werktage: Kalender* hinzufügen | Karten erscheinen (das Skript wird beim Laden der Seite angemeldet) |
| N12-4 | Testinstanz 2026.10 mit Werktage aus HACS, Update auf 2026.11 | Werktage bleibt installiert; Update-Entität behält ihre Entitäts-ID; Karten laden weiter |
| N12-5 | Vor N12-1 oder einem Update: Debug-Protokollierung der Integration *Marketplace* einschalten, danach das Protokoll lesen | Download von `…/releases/download/<tag>/werktage.zip` (ADR 9). Nennt das Protokoll keine URL: als nicht prüfbar vermerken; Ersatzbeleg ist die gespeicherte Kopie von `hacs.json` in `.storage/marketplace.repositories` (`zip_release: true`, `filename: werktage.zip`). Den Download-Zähler nicht nutzen: Alle Nutzer zählen mit |
| N12-6 | Nur zur Information: Pfad des Downloads aus N12-5 | enthält kein abgeschnittenes `tags/` (HACS-Fehler aus ADR 4); Ergebnis in ADR 4 eintragen |

### N13 · Feiertagsnamen in der Sprache der Installation (#33, 0.3.2)

Automatisch abgedeckt: `tests/test_sources_storage.py` (Zuordnung der Sprachcodes, auch Hongkong, Macau, St. Vincent und Norwegisch; Namen unabhängig von `LANG`), `tests/test_integration.py` (Entfernen nach Namensteil in beiden Sprachen).

| # | Schritt | Erwartet |
|---|---|---|
| N13-1 | Systemsprache Deutsch: Kalender *Freie Tage* eines Bewohners, Monat mit einem Feiertag | Feiertag mit deutschem Namen, z. B. „Tag der Deutschen Einheit“, wie bisher |
| N13-2 | Nur Testinstanz: Systemsprache Englisch, Eintrag *Werktage* neu laden, dieselbe Ansicht und das Attribut `holiday_name` des Morgen-Sensors | Englischer Name („German Unity Day“); bis 0.3.1 je nach Container meist deutsch |
| N13-3 | Nur Testinstanz: Systemsprache Französisch, Eintrag neu laden | Feiertagsnamen in der Landessprache (Deutsch), weil die Bibliothek für Deutschland keine französischen Namen hat; Termintitel englisch wie in N10-5 |
| N13-4 | Nur Testinstanz: Systemsprache Englisch, Bundesland mit Fronleichnam (z. B. NW). *Werktage → Konfigurieren → Einstellungen → Region und Wochenende*, *Feiertage, die nicht gelten* (englisch: *Configure → Settings → Region and weekend*, *Holidays that do not apply*): eine Zeile „Fronleichnam“, eine Zeile „Ascension“; dann der Kalender *Freie Tage* im Mai 2027 | 6. Mai (Ascension Day) und 27. Mai (Corpus Christi) sind Werktage; 17. Mai bleibt „Pentecost Monday“. Ein Eintrag greift in der Sprache der Installation und in der Landessprache |

## Regressionssuite

Vor jedem Release vollständig, nach jedem Push die betroffenen Abschnitte. Schritte mit *Nur Testinstanz* nie auf einem Produktivsystem: Sie löschen Daten oder brauchen eine andere Installation.

### R0 · Start und Grundlagen

| # | Schritt | Erwartet |
|---|---|---|
| R0-1 | `bin/check` | grün |
| R0-2 | Nur Testinstanz: Neue Installation, Integration hinzufügen, fünf Schritte durchlaufen | Eintrag *Werktage* mit Haus-Gerät; Kalenderkarte zeigt Leerzustand mit nächstem Schritt („Bewohner hinzufügen“) (UX-11) |
| R0-3 | Erste Karte auf einem Dashboard einfügen, Seite neu laden | Karte rendert; ohne Neuladen „Konfigurationsfehler“ (Skript-URL ist Teil der Seite) — dokumentiert in README |
| R0-4 | Integration entladen und neu laden (*Neu laden* im Eintrag) | Entitäten bleiben, kein Fehler im Log |
| R0-5 | Nur Testinstanz: Integration entfernen | Store `.storage/werktage.data` gelöscht, Geräte entfernt |

### R1 · Kernaufgabe 1 — einen Tag frei schalten (1 Tipp)

| # | Schritt | Erwartet |
|---|---|---|
| R1-1 | Kalenderkarte, Kürzel eines Bewohners an einem Werktag tippen | Schalter sofort markiert (optimistisch), Sensor `sensor.<name>_morning` wechselt auf `day_off`, `reason: exception` |
| R1-2 | Denselben Schalter erneut tippen | zurück zum Standard; `reason` wieder `weekday`/`weekend`/… |
| R1-3 | Kürzel an einem Wochenendtag tippen | Rückfrage „alle arbeiten am freien Tag“ nur beim Haus-Schalter; Einzelperson wird Werktag |
| R1-4 | Tag in der Vergangenheit tippen | ohne Rückfrage (P28 Einzeltage) |

### R2 · Kernaufgabe 2 — Zeitraum setzen (3 Interaktionen)

| # | Schritt | Erwartet |
|---|---|---|
| R2-1 | Zeitraumkarte: Person, Bis-Datum, *Übernehmen* | Vorschau nennt Anzahl Tage; danach Ausnahmen gesetzt |
| R2-2 | Von > Bis | Validierungsfehler in der Karte, kein Dienstaufruf |

### R3 · Kernaufgabe 3 — Morgenstatus ablesen

| # | Schritt | Erwartet |
|---|---|---|
| R3-1 | `sensor.<name>_morning`, `_evening`, `binary_sensor.<name>_workday` je Bewohner, Raum, Haus | Attribute `reason`, `holiday_name`, `next_workday`, `next_day_off`; Räume und Haus zeigen `residents` und `rule` |
| R3-2 | Blueprint *Morgens öffnen* mit einem Cover anlegen | Automation läuft an der Uhrzeit des Tagesstatus |
| R3-3 | 00:00:10 abwarten (oder Uhr stellen) | Sensoren wechseln den Tag; bei Feiertagsfehler Logeintrag, Tag wechselt trotzdem (P33) |

### R4 · Bewohner, Räume, Haus (Optionen-Menü und Karten)

| # | Schritt | Erwartet |
|---|---|---|
| R4-1 | *Konfigurieren → Bewohner*: Rolle Schüler ab Datum, Kürzel | Bewohnerkarte zeigt ihn; `calendar.<name>_days_off` listet Ferien |
| R4-2 | Wochenmuster (freie Wochentage) setzen, dann „wie Haushalt“ | Rückfrage bei rückwirkendem Datum; Vergangenheit unverändert (#11) |
| R4-3 | Raum zuweisen, Regel wechseln | Raum-Sensor folgt der Regel; Raum ohne Bewohner hat keine Entitäten |
| R4-4 | Hausbewohner explizit wählen, dann „nach Rolle“ | Haus folgt der Auswahl ab `valid_from`; frühere Tage unverändert |

### R5 · Schulferien und Feiertage

| # | Schritt | Erwartet |
|---|---|---|
| R5-1 | Quelle OpenHolidays, Land/Region wählen | Prüfabruf beim Einrichten; Statuszeile „bekannt bis“ |
| R5-2 | Quelle *Kalender* mit einem Kalender ganztägiger Ereignisse | Ferien aus dem Kalender; Attribution leer |
| R5-3 | Netz trennen, *Schulferien aktualisieren* aufrufen | Reparaturhinweis nach drei Fehlschlägen; Tage bleiben Werktag mit `reason: unknown` nur außerhalb des bekannten Bereichs |
| R5-4 | Zusätzlicher Feiertag `YYYY-MM-DD Name` in den Einstellungen | Tag frei mit `holiday_name`; entfernter Feiertag wird Werktag |

### R6 · Update und Rollback (OPS-02, `docs/BETRIEB.md`)

| # | Schritt | Erwartet |
|---|---|---|
| R6-1 | Nur Testinstanz mit HACS (2026.1–2026.10): neue Version herunterladen, Neustart | Daten erhalten; bei Store-Migration Logzeile mit alter und neuer Version |
| R6-2 | Nur Testinstanz mit HACS (2026.1–2026.10): vorherige Version erneut herunterladen | Nur zulässig, wenn die Store-Version nicht gestiegen ist; sonst `.storage/werktage.data` aus dem Backup zurückspielen (BETRIEB.md § Rollback) |
| R6-3 | Marketplace (≥ 2026.11): Backup anlegen, *Einstellungen → Updates → Werktage* installieren, Neustart | Daten erhalten; `update.werktage` danach `off` mit der neuen Version; bei Store-Migration Logzeile mit alter und neuer Version |
| R6-4 | Nur Testinstanz: Backup von vor R6-3 wiederherstellen | Vorige Version läuft mit dem Stand von vor dem Update; Datum der Probe in BETRIEB.md § 3 eintragen (#31) |

### R8 · Companion-App

| # | Schritt | Erwartet |
|---|---|---|
| R8-1 | Dashboard mit Karten in der App öffnen | Karten rendern wie im Browser |
| R8-2 | Nach einem Update „Konfigurationsfehler“ auf jeder Karte | Einmal *Einstellungen → Companion-App → Fehlerbehebung → Frontend-Cache zurücksetzen*; danach normal (README, Hinweis 0.2.1) |

### R9 · Barrierefreiheit und Mobile (UX-08, UX-09)

| # | Schritt | Erwartet |
|---|---|---|
| R9-1 | Kalenderkarte nur mit Tastatur | Schalter per Tab erreichbar, `role="switch"`, Fokus sichtbar, Leertaste schaltet |
| R9-2 | Breite 360 px | Listenansicht, kein horizontales Scrollen |
| R9-3 | Dunkles Theme | Legende und Schalter lesbar (Kontrast), gestreifte „teilweise“-Fläche erkennbar |

## Protokoll je Issue (Abnahme)

### #6 · Anzeigename Werktage
- [ ] N1-1 bis N1-3 — Beleg: Screenshot HACS und Integrationsliste

### #15, #16, #26 · 0.3.1 am Host des Eigentümers (per API geprüft, 2026-11-18, Home Assistant 2026.11.2)
- [x] N10-2 — Kalender *Freie Tage*: „Frei“, „Wochenende“, Feiertagsnamen; deutsch wie die Systemsprache
- [x] N11-1 — Eintrag geladen, keine Reparaturhinweise, kein ERROR oder WARNING von `custom_components.werktage*`; Dateien gleich dem Tag
- [x] N11-4 ohne Speichern — `werktage.get_days` antwortet, das Formular *Bewohner* erscheint fehlerfrei
- [ ] N10-1 (am Host kein Export eingerichtet), N10-3, N10-4, N11-2, N11-3, N11-4 Speichern — in der Oberfläche

### #28 · Marketplace (Teilergebnis am Host des Eigentümers, 2026-11-18)
- [x] Wechsel von `deploy.sh` zum Marketplace (0.3.0 neu installiert), dann Update auf 0.3.1 mit Neustart: Dateien gleich dem Tag, `update.werktage` mit Plattform `marketplace`, Daten erhalten (BETRIEB.md § 2 Punkt 6)
- [x] Vor der Bestätigung der Warnung scheitert `update.install` (BETRIEB.md § 2 Punkt 3)
- [x] 0.3.1 erschien sofort nach dem Neuladen des Marketplace-Eintrags
- [ ] N12-1 bis N12-4 — Testinstanz (der Host hatte nie HACS)
- [ ] N12-5, N12-6 — auf der Standardstufe schreibt der Marketplace keine Download-URL; Ersatzbeleg: gespeicherte `hacs.json` mit `zip_release: true` und `filename: werktage.zip`
