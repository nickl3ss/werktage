# PROJECT — Werktage

> Das **Ist**: Architektur, Datenmodell, Zustände, Entscheidungen, Invarianten, Löschkonzept, Bedrohungsmodell. Das **Soll** steht in `specification.md` (englisch, Entscheidungen P1–P37). Vorlage aus `nickl3ss/standards` (ARC-21, PRO-12). Stand: 0.3.2.

---

## 1 · Kontext und Container (C4 Stufe 1–2)

```
Bewohner am Handy ──► Dashboard-Karten (custom:werktags-*) ──┐
Administrator      ──► Optionen-Menü, Dienste (werktage.*)   ├──► Integration werktage ──► OpenHolidays API (HTTPS, nur lesen)
Automationen       ──► Sensoren, Binärsensoren, Kalender     ┘          │                  python-holidays (lokal, Executor)
                                                                        ▼                  calendar.* (lesen: Schulferien, persönliche Kalender; schreiben: Export)
                                                        .storage/werktage.data · Config-Eintrag
```

Werktage ist eine Custom Integration, die in jedem Home Assistant ≥ 2026.1 läuft (Katalog `hacs/default`: ab 2026.11 über den eingebauten Marketplace, davor über HACS). Sie entscheidet je Person, ob ein Tag ein Werktag oder frei ist, und leitet daraus Morgen- und Abendmodus für Person, Raum und Haus ab. Es gibt keinen Server des Autors, keine Konten, keine Telemetrie; der einzige eigene Netzzugriff ist der monatliche Abruf der Schulferien. Kalender werden ausschließlich über Home-Assistant-Entitäten gelesen (Schulferienquelle, persönliche Kalender) und beschrieben (Export).

## 2 · Module und Verträge

| Modul | Besitzt | Darf nicht | Kürzel |
|---|---|---|---|
| `lib/openholidays/src/openholidays/` | HTTP-Client, Modelle, Fenster ≤ 1095 Tage, eigene Version | Home Assistant importieren; Daten interpretieren | `LIB` |
| `custom_components/werktage/rules.py` | Tagestyp, Gründe, Historie (`History[T]`), Kombination Raum/Haus, `next_day` | I/O, Home Assistant, Uhr lesen | `INT` |
| `sources.py` | Feiertage (python-holidays), Jahresspannen, Schulferien aus Perioden | Home Assistant | `INT` |
| `storage.py` | JSON ↔ Datentypen, `DATA_VERSION`, additive Migration | Home Assistant, Regeln | `INT` |
| `export.py` | Plan des Exports: gewünschte Termine je Bewohner und Tag, Abgleich mit den eigenen (Marker `werktage:`), Titel aus übergebenen Übersetzungen | Home Assistant, I/O | `INT` |
| `coordinator.py` | Store und `async_commit`, Rebuild, Zeitplan (00:00:10 Rebuild, 03:30 Prüfung), Schreibdienste, Hinweise zu Personen und Bereichen; ruft die Teile `school_holidays.py` und `calendars.py` (#16) | Entitätszustände direkt setzen (nur `_notify`); Kalender oder die API selbst ansprechen | `INT` |
| `school_holidays.py` | Schulferien je Quelle: Abruf (Bibliothek; Kalender über `calendars.py`), höchstens einer in 30 Tagen, Cache je Quelle, Aufräumen, Hinweise *nicht erreichbar* und *unvollständig*; Prüfabruf der Einrichtung; Quellenauswahl für Bewohner | Store direkt schreiben (nur über `async_commit`); HTTP ohne Bibliothek | `INT` |
| `calendars.py` | **Adapter zu den Kalender-Entitäten** (ARC-12): ganztägige Termine lesen, Kalenderauswahl, Export ausführen (eigene Termine mit UID lesen, anlegen, löschen); darauf die Teile *persönliche Kalender* (#2) und *Export* (#3); Termintitel aus den Übersetzungen (#15) | fremde Termine anfassen (nur Marker); Store direkt schreiben | `INT` |
| `sensor.py` `binary_sensor.py` `calendar.py` `entity.py` | Entitäten und Geräte je Bewohner, Raum, Haus | Regeln rechnen, Store schreiben | `INT` |
| `services.py` `services.yaml` | Schemas, Admin-Prüfung, Antwortdienste | Regeln rechnen | `INT` |
| `config_flow.py` | Fünf Einrichtungsschritte, Optionen-Menü, Prüfabruf | Store direkt schreiben (nur über den Coordinator) | `INT` |
| `frontend.py` `www/` | Einzige Auslieferung des Karten-Bundles unter `/werktage_static/…?v=<hash>` | eigene WebSocket-API, Panel | `INT` |
| `diagnostics.py` `repairs` | Zählungen und Konfiguration | Namen, Personen-IDs ausgeben | `INT` |
| `frontend/src/logic.js` `cards.js` | Vier Karten und Editor; lesen Entitäten (`platform === "werktage"`) und Dienste mit Antwort | Direktzugriff auf Store oder HTTP | `CARDS` |
| `tools/` | Bundle bauen, Bibliothek kopieren, Veröffentlichung prüfen, Windows-Stubs | Laufzeitcode | `CI` |

Abhängigkeitsrichtung: Karten → Entitäten/Dienste → Coordinator → Teile (`school_holidays.py`, `calendars.py`) → Regeln/Quellen/Store/Exportplan → Bibliothek; die Teile kennen den Coordinator nur als Typ und schreiben über `async_commit`. Keine Import-Zyklen (ARC-01, ARC-05); `rules.py`, `sources.py`, `storage.py`, `export.py` und die Bibliothek importieren nichts aus Home Assistant (Invariante 3, Test `tests/test_quality.py::test_pure_modules_and_library_import_nothing_from_home_assistant`).

## 3 · Datenmodell

**Store `.storage/werktage.data`** (`storage.py`, `DATA_VERSION` 3 ab 0.3.0; Schlüssel sind interne IDs, nie Namen):

| Feld | Typ | Bedeutung | Personenbezug |
|---|---|---|---|
| `residents[<person_id>].roles` | `History[Role]` (`adult` · `pupil` · `none`), Schritte mit `valid_from` | Rolle ab Datum; `none` beendet die Mitgliedschaft | Personen-ID aus `person.*` (stabil über Umbenennungen) |
| `residents[].short_name`, `order` | 1–2 Zeichen, Reihenfolge | Anzeige in den Karten | Kürzel ist vom Nutzer gewählt |
| `residents[].school_holiday_source` | Quellenschlüssel oder `null` | eigene Schulferienquelle (`openholidays:DE-HE`, `calendar:<entity>`), sonst die der Installation (#1) | Schulort |
| `residents[].days_off_calendar`, `workdays_calendar`, `calendar_keyword` | Entitäts-IDs, Stichwort | persönliche Kalender als Quelle freier Tage bzw. zusätzlicher Werktage (#2, P36) | Abwesenheitsmuster |
| `calendar_days[<person_id>]` | `days_off[]`, `workdays[]`, `known_from`, `known_to`, `fetched_at` | was die Kalender zuletzt sagten; täglich und 30 s nach einer Kalenderänderung neu gelesen | Abwesenheitsmuster |
| `residents[].off_weekdays` | `History[frozenset[int] \| None]` | persönliche freie Wochentage ab Datum; `None`-Schritt = Haushaltswochenende (P29, #11) | Arbeitsmuster |
| `rooms[<area_id>].residents` | `History[frozenset[str]]` | Bewohner eines Raums ab Datum | Bereichs-ID |
| `rooms[].morning_rule`, `evening_rule` | `day_off_wins` · `workday_wins` | Kombinationsregel | — |
| `exceptions[<date>][<person_id>]` | `DayType` (`workday` · `day_off`) | manuelle Ausnahme, relativ zum Standard normalisiert | Abwesenheitsmuster |
| `school_holidays[<key>]` | je Quellenschlüssel: `source`, `periods[]` (start, end, name), `known_from`, `known_to`, `fetched_at` (UTC), `failures` | Cache je Quelle in Benutzung (Installation und Bewohner, #1); frühere Jahre bleiben erhalten; ungenutzte Quellen werden beim Abruf entfernt | — (öffentliche Daten, ODbL) |
| `house.residents` | `History[frozenset[str] \| None]` | explizit gewählte Hausbewohner; `None`-Schritt = nach Rolle (P30, #11) | — |

**Config-Eintrag** (`const.py`): Land, Region, Wochenende, Schulferienquelle (`openholidays` · `calendar` · `none`) und Kalender-Entität, zusätzliche und entfernte Feiertage, Hausrollen, Haus-Morgen-/Abendregel, `admin_only`; Export (#3): `export_calendar`, `export_weeks`, `export_persons`, `export_weekends`. Daten sind lokale Kalendertage; nur `fetched_at` ist ein UTC-Zeitpunkt. Namen kommen zur Laufzeit aus dem HA-Personenregister und werden nie gespeichert.

**Entitäten** je Bewohner, Raum, Haus: `sensor.<x>_morning` (`workday` · `day_off`), `sensor.<x>_evening` (`before_workday` · `before_day_off`), `binary_sensor.<x>_workday`, je Bewohner `calendar.<x>_days_off`, am Haus `calendar.<haus>_school_holidays` (nur mit Schulferienquelle, #14); Attribute `reason`, `holiday_name`, `next_workday`, `next_day_off`, bei Raum und Haus `residents`, `rule`. `unique_id` = `<entry_id>_<resident|room|house>_<key>`. Raum-Geräte tragen den Bereichsnamen, liegen aber nicht im Bereich (sonst doppelte IDs).

## 4 · Zustände

| Zustand | Bedeutung | Übergänge (von → nach, Auslöser) | Ablauf / Watchdog |
|---|---|---|---|
| Tag je Person: `workday` / `day_off` mit `reason` (`workday`, `weekend`, `public_holiday`, `school_holiday`, `exception_day_off`, `exception_workday`, `calendar_day_off`, `calendar_workday`, `unknown`) | Ergebnis der Regeln für einen Kalendertag | rechnet jeder Rebuild neu | Mitternacht 00:00:10 (P33: Fehler protokolliert, Tag wechselt mit bekannten Daten) |
| Schulferien-Cache: `fresh` (fetched_at < 30 Tage) · `due` · `down` (`failures` ≥ 3 → Reparaturhinweis `school_holidays_unreachable`) · `incomplete` (ab Oktober fehlt der Sommer des Folgejahres → `school_holidays_incomplete`) | Verfügbarkeit der Quelle | `due` → Abruf 03:30 oder nach dem Start; Erfolg → `fresh`, Misserfolg → `failures + 1`; Vollständigkeit wird beim Laden, um Mitternacht und nach jedem Abruf geprüft | Tage außerhalb `known_from`–`known_to` → `unknown` → Werktag (P5) |
| Config-Eintrag: `loaded` · `setup_error` (`store_unreadable`, `country_unsupported`) | Lebenszyklus | Laden → Fehler bei beschädigtem Store oder unbekanntem Land; Entladen ohne Neustart | Reload über HA |
| Reparaturhinweise `person_missing`, `area_missing` | Person oder Bereich in HA gelöscht, aber im Store | jeder Rebuild prüft; Hinweis verschwindet, wenn der Eintrag entfernt ist | — |
| Reparaturhinweise `school_holidays_unreachable`, `school_holidays_incomplete` (Installation: schlichte ID; Bewohnerquelle: Suffix `_<key>`), `export_failed` | Quelle nicht erreichbar oder unvollständig; Zielkalender nimmt Termine nicht an | nach Abruf, beim Laden, um Mitternacht bzw. nach jedem Export; gelöscht beim nächsten Erfolg oder wenn die Quelle nicht mehr benutzt wird | — |

## 5 · Fremdsysteme und ihre Regeln (REC-07)

| System | Zugriff | Regeln aus den Nutzungsbedingungen | Fallback bei Ausfall |
|---|---|---|---|
| OpenHolidays API (`openholidaysapi.org`) | HTTPS GET über `lib/openholidays`, HA-Session, Timeout 15 s, `User-Agent werktage/<version> (+repo)` | ODbL 1.0: Namensnennung (`attribution` an jeder Entität und Karte), keine Ferientermine im Repo; höchstens ein Abruf je 30 Tage je Quelle, Fenster ≤ 1095 Tage, drei Kalenderjahre | Cache bleibt; `failures` zählt; ab 3 Reparaturhinweis; unbekannte Tage → Werktag |
| python-holidays | lokal im Executor (`sources.public_holiday_names`); Namen in der Sprache der Installation, sonst der Landessprache, nie nach dem Locale des Servers (ADR 19) | MIT; wird von HA mitgeliefert | Fehler um Mitternacht → bekannte Feiertage bleiben (P33); beim Laden → `country_unsupported` |
| Home-Assistant-Kalender (`calendar.get_events`) | Schulferienquelle `calendar`, persönliche Kalender (#2) | ganztägige Ereignisse = Schulferien bzw. freie Tage/Werktage | `FetchFailed` wie oben bzw. letzte Tage bleiben; Attribution leer |
| Zielkalender des Exports (Entitätsmethoden, #3) | nur wenn `export_calendar` gesetzt; Integration muss Termine anlegen und löschen können | nur eigene Termine (Marker `werktage:`) anlegen und löschen; fremde nie anfassen | Reparaturhinweis `export_failed`, Wiederholung nach jeder Änderung und täglich |
| Home Assistant selbst | Personen-, Bereichs-, Entitäts- und Issue-Register; `Store`; Zeitplaner | Entladen ohne Neustart; Diagnose ohne Namen | — |

## 6 · Leistungsbudgets (PERF-01)

| Kernfluss | Budget (p95) | Messung |
|---|---|---|
| Tag frei schalten: `set_days` → Store → Rebuild → Sensoren | < 200 ms für 10 Bewohner, 4 Räume | `tests/test_perf.py::test_set_days_rebuild_budget` |
| Kalenderkarte laden: `get_days` 26 Wochen für 10 Bewohner | < 300 ms | `tests/test_perf.py::test_get_days_budget` |
| Mitternachts-Rebuild mit `next_workday`/`next_day_off` je Bewohner | < 500 ms für 10 Bewohner | `tests/test_perf.py::test_midnight_rebuild_budget` |
| Fremdaufrufe | ≤ 1 Abruf je 30 Tage und Quelle, ≤ 3 Fenster je Abruf | `tests/test_quality.py::test_school_holidays_are_fetched_after_boot_and_checked_daily`, `lib/openholidays/tests/test_client.py::test_long_ranges_are_fetched_in_windows_of_at_most_1095_days` |

Gemessene Werte stehen als Kommentar in `tests/test_perf.py` (Windows, Python 3.14, 2026-10-20); die Schwellen liegen beim Fünffachen, damit die CI nicht flackert (TST-14).

## 7 · Architekturentscheidungen (ADR)

| # | Entscheidung | Grund | Verworfen | Datum | Status |
|---|---|---|---|---|---|
| 1 | Drei Teile: Bibliothek · Integration · Karten (P15, P34) | kernfähig; Bibliothek ohne HA ist Voraussetzung für Core | Monolith; eigene WebSocket-API für die Karten; Panel | 2026-09-29 | gültig |
| 2 | Fehlende Daten = Werktag mit `reason: unknown` (P5) | lieber pünktlich geweckt als verschlafen | „unbekannt = frei“; Entität `unavailable` | 2026-09-29 | gültig |
| 3 | Historie mit `valid_from` statt Überschreiben (3.4, P26) | Vergangenheit bleibt prüfbar; Ausnahmen bleiben gültig | nur aktueller Zustand | 2026-09-30 | gültig |
| 4 | Domain `werktage` statt `werktags` | HACS entfernt `tags/` aus jeder Download-URL | auf HACS-Fix warten | 2026-10-02 (0.2.0) | gültig; ob der Marketplace (2026.11) denselben Fehler hat, prüft N12-6 (#28) |
| 5 | Karten-URL stabil + `?v=<hash>` | gecachte Seite darf nie einen gelöschten Pfad laden | Hash im Pfad | 2026-10-06 | gültig |
| 6 | Lokale Markenbilder (`brand/icon*.png`), nur Icon | brands-Repo nimmt keine Custom-Integrationen mehr; HA leitet Logo aus Icon ab | PR an `home-assistant/brands`; doppelte Logo-Dateien (#13) | 2026-10-20 | gültig |
| 7 | Anzeigename **Werktage** (P35, #6); technische Namen bleiben (`custom:werktags-*`, `werktags-cards.js`) | ein Name für Domain und Produkt; Kartennamen zu ändern bräche Dashboards | „Werktags“ behalten und den Unterschied erklären | 2026-10-20 | gültig |
| 8 | Rückkehr zum Haushalts-Standard ist ein Schritt ab `valid_from` (`None`), keine Löschung (#11) | Spezifikation 3.4; Rückfrage in den Karten muss wahr sein | Historie leeren (0.1.0–0.2.3) | 2026-10-20 | gültig, ersetzt Verhalten bis 0.2.3 |
| 9 | Release als ZIP-Asset (`hacs.json` `zip_release`, #7) | GitHub zählt Asset-Downloads; Bundle und Bibliothek im Asset sind geprüft | Quell-Archiv des Tags (nicht zählbar) | 2026-10-20 | gültig; ältere Releases ohne Asset sind über HACS nicht mehr wählbar; der Marketplace (2026.11) liest dieselbe `hacs.json`; ob er aus dem Asset lädt, prüft N12-5 über die Download-URL, denn am Zähler laden alle Nutzer mit (#28) |
| 10 | Standard `nickl3ss/standards` Stufe **Gold** | öffentliches Repo mit Fremdnutzern | Silber mit Ziel Gold | 2026-10-20 | gültig |
| 11 | Sprache: Produkt und Code Englisch, Prozessdoku und Reviews Deutsch | internationale Nutzer (Marketplace, HACS); Standard-Vorlage ist deutsch | alles Deutsch; alles Englisch | 2026-10-20 | gültig |
| 14 | Export in einen geteilten Kalender über die HA-Kalender-Entität (Entitätsmethoden `async_get_events`, `async_create_event`, `async_delete_event`), nur eigene Termine mit Marker (P37) | kein eigener CalDAV-Client (Zugangsdaten, Server-Eigenheiten doppelt wäre ein Schritt weg vom Core); Zwei-Wege-Abgleich bewusst ausgeschlossen | eigener CalDAV-Client; Dienst `calendar.create_event` (keine UIDs, kein Löschen) | 2026-10-21 | gültig |
| 13 | Kalendertage liegen zwischen Standard und Ausnahme (`exception ?? calendar ?? default`, P36); nichts wird in Kalender zurückgeschrieben | Korrektur bleibt in der Karte möglich; Zwei-Wege-Abgleich ist der Punkt, an dem solche Funktionen unzuverlässig werden | Kalender als Ausnahmen importieren (verliert die Korrektur); Kalender über dem Standard **und** der Ausnahme | 2026-10-21 | gültig |
| 12 | Windows-Entwicklung über Stubs (`tools/windows_dev.py`, `conftest.py`) statt WSL | Tests laufen in 18 s lokal; kein Neustart, keine Admin-Rechte | WSL; nur CI | 2026-10-20 | gültig |
| 15 | Coordinator als Kern mit zwei Teilen (#16): `school_holidays.py` (Schulferien je Quelle) und `calendars.py` (Adapter zu den Kalender-Entitäten, darauf persönliche Kalender und Export); die Teile halten einen Verweis auf den Coordinator und schreiben über `async_commit` | vier Verantwortungen auf 890 Zeilen (ARC-07); Kalender in den Tests an einer Stelle gemockt (`calendars.calendar_entity`) | Mixins (dieselbe Klasse, nur verteilt); reine Funktionen mit langen Parameterlisten | 2026-11-15 | gültig |
| 16 | Termintitel aus den Übersetzungen der Integration: Gründe des Morgen-Sensors, für Ausnahmen und Kalendertage sein Zustand *frei* (#15) | eine Quelle für dieselben Begriffe; fehlende Sprachen fallen über Home Assistant auf Englisch zurück | eigene Texttabelle in `export.py` (bis 0.3.0) | 2026-11-15 | gültig |
| 17 | Schemas zur Laufzeit aus `voluptuous`, für mypy aus `probatio` (`TYPE_CHECKING`, #26) | Home Assistant ≥ 2026.10 bildet `voluptuous` auf `probatio` ab und typisiert dagegen; 2026.1 kennt `probatio` nicht | `cast` oder `type: ignore` an jeder Stelle; Mindestversion 2026.10 | 2026-11-15 | gültig bis zur Mindestversion 2026.10, dann direkt `import probatio`. Bis dahin bestehen Namen, die es nur in probatio gibt, mypy, scheitern aber unter 2026.1; das fängt der Job `minimum-ha` |
| 18 | Host des Eigentümers installiert und aktualisiert über den Marketplace wie alle Nutzer (#30) | ein Weg für dieselben Dateien; jedes Release geht den Weg der Nutzer (Katalog, `werktage.zip`, Update-Entität); nur veröffentlichte Versionen | `git archive <tag>` + `deploy.sh` (bis 0.3.0): zweiter Weg neben dem Marketplace, prüft den Weg der Nutzer nicht | 2026-11-18 | gültig; Rückweg ist das Backup, die Probe auf einer Testinstanz steht noch aus (BETRIEB.md § 3, #31). OPS-14 nennt `git archive <tag>` + `deploy.sh`; sein Zweck (nur veröffentlichte Versionen, keine Entwicklung auf dem Host) bleibt erfüllt, Ausnahme in `standards.yaml`. `deploy.sh` bleibt für Installationen von Hand |
| 19 | Feiertagsnamen in der Sprache der Installation, sonst der Landessprache (#33). `sources.holiday_language` bildet den Code von Home Assistant auf einen der Bibliothek ab: genau, dann die Landessprache bei gleicher Sprache (`zh-Hant` in Hongkong → `zh_HK`), dann eine andere Region derselben Sprache (`en` in Deutschland → `en_US`), sonst die Landessprache. Einträge *Feiertage, die nicht gelten* mit Namensteil treffen die Namen in beiden Sprachen | Für einen Code, den sie nicht kennt (Home Assistants `en`), ließ die Bibliothek gettext nach `LANG` des Prozesses wählen: die Namen hingen vom Container ab. Beide Sprachen beim Entfernen, damit Einträge aus der Zeit vor 0.3.2 weiter greifen; ein Treffer zu viel macht einen Tag zum Werktag, die sichere Seite (ADR 2) | Code unverändert weitergeben (bis 0.3.1); nur `en` abbilden wie die Kernintegration `holiday` (`en-GB` in Deutschland, `nb` auf den Färöern bekämen die Landessprache); beim Entfernen nur die angezeigten Namen (ein Eintrag „Fronleichnam“ fiele auf englischen Installationen still weg) | 2026-11-28 | gültig |

## 8 · Invarianten (nie verletzen) — jede mit Test (ARC-22)

1. **Fehlende Daten sind ein Werktag mit `reason: unknown`, nie stillschweigend frei** — `tests/test_rules.py::test_unknown_school_holidays_count_as_workday_with_reason_unknown`, `::test_combine_without_residents_is_unknown_and_a_workday`, `tests/test_integration.py::test_unknown_days_count_as_workday`.
2. **Eine Änderung heute schreibt die Vergangenheit nie um** (Rollen, Räume, Wochenmuster, Hausbewohner gelten ab `valid_from`) — `tests/test_rules.py::test_role_none_ends_membership_without_touching_the_past`, `::test_history_uses_the_step_valid_on_the_day`, `::test_exceptions_survive_a_role_change`, `tests/test_integration.py::test_returning_to_the_household_weekend_keeps_the_past` (#11).
3. **Die Bibliothek und die reinen Module importieren nichts aus Home Assistant; die Integration erreicht die API nur über die Bibliothek** — `tests/test_quality.py::test_pure_modules_and_library_import_nothing_from_home_assistant`, `tests/test_vendor.py::test_vendored_openholidays_is_in_sync`.
4. **Keine Hausdaten im Repository und in der Historie; Autoren nur No-Reply** — `tools/check_publication.py --areas` in `bin/check` (0 Befunde Pflicht).
5. **Der Tag wechselt um Mitternacht auch bei Fehlern** — `tests/test_integration.py::test_midnight_rebuild`, `::test_midnight_survives_a_public_holiday_error`.
6. **Höchstens ein Abruf je 30 Tage und Quelle, Fenster ≤ 1095 Tage, eigener User-Agent mit Manifest-Version** — `tests/test_quality.py::test_school_holidays_are_fetched_after_boot_and_checked_daily`, `::test_user_agent_reports_the_manifest_version`, `lib/openholidays/tests/test_client.py::test_school_holidays_sends_the_right_query_and_user_agent`, `::test_long_ranges_are_fetched_in_windows_of_at_most_1095_days`.
7. **Karten lesen nur Entitäten und Dienste mit Antwort; `frontend.py` ist die einzige Auslieferung** — `tests/test_quality.py::test_cards_are_registered_once_when_the_frontend_is_loaded`, `::test_frontend_is_the_only_delivery_and_there_is_no_websocket_api`.
8. **Mit `admin_only` ändern nur Administratoren Daten; Lesen bleibt für alle** — `tests/test_integration.py::test_admin_only_blocks_non_admins`.
9. **Diagnose enthält Zählungen und Konfiguration, nie Namen oder IDs** — `tests/test_quality.py::test_diagnostics_hold_counts_but_no_names`.
10. **Blockierendes läuft im Executor** (python-holidays, Dateizugriff) — `tests/test_config_flow.py::test_the_holidays_library_never_runs_in_the_event_loop`, `tests/test_quality.py::test_cards_are_registered_once_when_the_frontend_is_loaded` (Bundle-Prüfung im Executor).
11. **Version an genau einer Stelle** — `tests/test_quality.py::test_user_agent_reports_the_manifest_version`, `tests/test_cards_build.py`.
12. **Der Store ist versioniert; Migrationen sind additiv; ein neuerer Store wird abgelehnt, nie überschrieben** — `tests/test_sources_storage.py::test_older_data_reads_as_the_current_version`, `::test_newer_version_is_refused`, `tests/test_quality.py::test_unreadable_store_and_unsupported_country_fail_the_setup`, `::test_a_store_with_missing_keys_fails_the_setup_with_the_translated_reason`.
13. **Ein Raum ist seine Bewohner: ohne Zuweisung keine Entitäten** — `tests/test_quality.py::test_a_rule_alone_does_not_create_a_room`, `::test_rooms_without_residents_are_dropped_when_loading`.
14. **Jeder Fehler-, Options- und Hinweisschlüssel ist in DE und EN übersetzt** — `tests/test_quality.py::test_every_error_key_is_translated`.
15. **Jeder in diesem Dokument zitierte Test existiert** — `tests/test_quality.py::test_every_test_named_in_project_md_exists`.

## 9 · Löschkonzept (REC-02)

| Daten | Inhalt | Frist | Durchsetzung |
|---|---|---|---|
| Store `.storage/werktage.data` | Bewohner, Räume, Ausnahmen, Haus, Schulferien-Caches, Kalendertage (`calendar_days`, Abwesenheitsmuster) | bis zum Entfernen der Integration | `async_remove_entry` löscht die Datei — `tests/test_quality.py::test_removing_the_integration_deletes_the_store` |
| Ausnahmen (manuelle Tage) | Datum → Person → Typ | bis der Nutzer sie zurücksetzt (`set_days status: default`) oder die Person `none` wird (Einträge bleiben, Entität wird `unavailable`) | Nutzer; keine automatische Frist, weil Historie (3.4) |
| Historienschritte (Rollen, Räume, Wochenmuster, Haus) | `valid_from` + Wert | unbegrenzt (prüfbare Vergangenheit); Schritt entfernbar über `remove_role`, `remove_room_assignment` | Nutzer |
| Schulferien-Cache | Perioden (öffentliche Daten), `fetched_at` | frühere Jahre bleiben; Quelle wechseln verwirft den Cache der alten Quelle | monatlicher Abruf ersetzt die drei aktuellen Jahre |
| Geräte verschwundener Bewohner/Räume | Register-Einträge | bis der Nutzer sie im Gerätedialog löscht | `async_remove_config_entry_device` erlaubt nur verschwundene — `tests/test_quality.py::test_only_devices_of_vanished_residents_and_rooms_may_be_deleted` |
| Logs | Warnungen/Fehler mit IDs, nie Namen | HA-Logrotation | Home Assistant |
| Diagnose-Download | Zählungen, Konfiguration | erzeugt auf Anforderung, nicht gespeichert | — |
| Exportierte Termine im Zielkalender (#3) | `<name>: <Grund>` je Bewohner und freiem Tag, Marker in der Beschreibung | gelöscht, sobald der Tag nicht mehr frei ist oder der Bewohner nicht mehr exportiert wird; Termine jenseits eines verkürzten Horizonts bleiben, bis sie in den Horizont fallen oder der Nutzer sie löscht; Export aus → bestehende Termine bleiben | Export nach jeder Änderung (5 s) und täglich |

## 10 · Bedrohungsmodell light (SEC-01) und Berechtigungsmatrix (SEC-17)

**Werte:** Abwesenheitsmuster des Haushalts (wer ist wann nicht zuhause), Personen- und Bereichs-IDs, Schulferien-Cache (öffentlich). **Vertrauensgrenze:** die Home-Assistant-Anmeldung; alles innerhalb von HA ist vertraut, alles von außen (API-Antworten, Kalenderinhalte) nicht.

| Eingang | Angreifer | Gegenmaßnahme |
|---|---|---|
| Dienste `werktage.*` (WebSocket/REST über HA) | Mitglied ohne Adminrechte | `voluptuous`-Schema je Dienst; Option `admin_only` prüft `context.user_id` bei jedem Schreibdienst (`services.py`); Lesedienste für alle |
| Config-Flow und Optionen | — | nur HA-Administratoren (HA-Regel); Eingaben validiert (Land, Region, Datumsformat, Kalender existiert) |
| OpenHolidays-Antwort | manipulierte oder fehlerhafte Daten | Schema-Prüfung in `lib/openholidays/models.py`; Plausibilität (Sommerferien je Jahr) vor Übernahme; Namen werden in den Karten maskiert (`esc()`) |
| Kalender-Entität als Quelle | Fremdtitel aus geteilten Kalendern | nur ganztägige Ereignisse; Titel maskiert; Fehler an der Grenze gefangen (`FetchFailed`) |
| Zielkalender des Exports | geteilter Familienkalender, andere Mitglieder | Werktage schreibt nur Termine mit eigenem Marker und löscht nur solche; der Marker nennt einen Hash der Personen-ID, nie die ID; Zugangsdaten hält die Kalender-Integration, nie Werktage |
| Statischer Pfad `/werktage_static/` | Fremder ohne Login | liefert nur das Bundle (ohne Daten); kein Verzeichnis-Listing; Cache-Header |
| Diagnose-Download | Mitbewohner mit Adminrechten | enthält keine Namen, keine IDs (Invariante 9) |
| Store-Datei | Mitbewohner mit Dateizugriff | außerhalb des Modells (wer `.storage` lesen kann, hat alle HA-Daten); beschädigte Datei → `store_unreadable`, nie Teilzustand |

| Rolle | Lesen (Sensoren, Kalender, `get_*`) | Schreiben (`set_*`, `remove_*`, `refresh_*`) | Einrichten (Flow, Optionen) |
|---|---|---|---|
| HA-Administrator | ja | ja | ja |
| HA-Nutzer, `admin_only` aus | ja | ja | nein |
| HA-Nutzer, `admin_only` an | ja | nein (`ServiceValidationError`) | nein |
| Nicht angemeldet | nein (HA-Auth); nur das Karten-Bundle | nein | nein |

Sicherheitsabnahme: Invarianten 8 und 9 im Tor; keine eigene Authentifizierung, keine Geheimnisse, keine Kryptografie. Meldeweg in `SECURITY.md`.
