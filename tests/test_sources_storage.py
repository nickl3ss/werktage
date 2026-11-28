"""Public holidays from the ``holidays`` library and the store round trip — no Home Assistant."""
from __future__ import annotations

import datetime as dt

import pytest

from custom_components.werktage import sources, storage
from custom_components.werktage.rules import (
    CombineRule,
    DayType,
    History,
    Reason,
    Resident,
    Role,
    Room,
    Step,
    default_day,
)
from custom_components.werktage.sources import SchoolHolidayPeriod

d = dt.date.fromisoformat


# --- public holidays ------------------------------------------------------------

def test_public_holidays_of_a_german_state_include_regional_ones():
    table = sources.public_holidays("DE", "NW", [2026])
    assert table[d("2026-10-03")]                       # nationwide
    assert d("2026-06-04") in table                      # Corpus Christi: regional, in NW
    assert d("2026-08-15") not in table                  # Assumption Day: not in NW
    assert d("2026-12-24") not in table                  # Christmas Eve is not a public holiday (P25)


def test_public_holidays_can_be_named_in_a_language():
    german = sources.public_holidays("DE", "NW", [2026], language="de")
    english = sources.public_holidays("DE", "NW", [2026], language="en_US")
    assert german[d("2026-10-03")] != english[d("2026-10-03")]
    fallback = sources.public_holidays("DE", "NW", [2026], language="xx")   # unsupported → default names
    assert d("2026-10-03") in fallback


GERMANY = ("de", "en_US", "th", "uk")   # what the library offers, per country
HONG_KONG = ("en_HK", "en_US", "th", "zh_CN", "zh_HK")
FAROE_ISLANDS = ("da", "en_US", "fo", "is", "no", "sv")


@pytest.mark.parametrize(("language", "supported", "default", "expected"), [
    ("de", GERMANY, "de", "de"),
    ("en", GERMANY, "de", "en_US"),                                      # Home Assistant's "en" is the library's "en_US"
    ("en-GB", GERMANY, "de", "en_US"),                                   # same language, other region
    ("EN_us", GERMANY, "de", "en_US"),                                   # case and separator do not matter
    ("pt-BR", ("en_US", "pt_BR"), "pt_BR", "pt_BR"),
    ("zh-Hant", ("en_US", "th", "zh_CN", "zh_TW"), "zh_CN", "zh_TW"),   # script → region
    ("zh-Hans", ("en_US", "th", "zh_CN", "zh_TW"), "zh_TW", "zh_CN"),
    ("zh-Hant", HONG_KONG, "zh_HK", "zh_HK"),                            # the country's own traditional Chinese …
    ("zh-Hans", HONG_KONG, "zh_HK", "zh_CN"),                            # … simplified only where asked for
    ("zh-Hant", ("en_MO", "en_US", "pt_MO", "th", "zh_CN", "zh_MO"), "zh_MO", "zh_MO"),
    ("en", HONG_KONG, "zh_HK", "en_HK"),                                 # the region's English before the American
    ("en", ("en_US", "en_VC"), "en_VC", "en_VC"),                        # the country's English is its default
    ("nb", FAROE_ISLANDS, "fo", "no"),                                   # Bokmål and Nynorsk are the library's "no"
    ("nn", FAROE_ISLANDS, "fo", "no"),
    ("fr", GERMANY, "de", "de"),                                         # no French names → the country's language
    (None, GERMANY, "de", "de"),
    ("en", (), None, None),                                              # a country without translations
])
def test_holiday_language_maps_home_assistant_codes(language, supported, default, expected):
    """Home Assistant's BCP 47 code → the library's code for the country (#33)."""
    assert sources.holiday_language(language, supported, default) == expected


@pytest.mark.parametrize("locale", [None, "C.UTF-8", "de_DE.UTF-8", "en_US.UTF-8"])
def test_holiday_names_do_not_depend_on_the_process_locale(monkeypatch, locale):
    """Without a mapping the library let gettext choose by LANG: German or English names by chance (#33)."""
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(variable, raising=False)
    if locale:
        monkeypatch.setenv("LANG", locale)
    unity = d("2026-10-03")
    assert sources.public_holidays("DE", "NW", [2026], "en")[unity] == "German Unity Day"
    assert sources.public_holidays("DE", "NW", [2026], "de")[unity] == "Tag der Deutschen Einheit"
    assert sources.public_holidays("DE", "NW", [2026], "fr")[unity] == "Tag der Deutschen Einheit"
    assert sources.public_holidays("DE", "NW", [2026])[unity] == "Tag der Deutschen Einheit"


def test_public_holiday_names_come_in_the_installation_language_and_the_country_language():
    """Removal by name matches both tables (#33)."""
    shown, native = sources.public_holiday_names("DE", "NW", range(2026, 2028), "en")
    assert shown[d("2026-06-04")] == "Corpus Christi" and native[d("2026-06-04")] == "Fronleichnam"
    assert shown.keys() == native.keys() and d("2027-05-27") in shown       # every year of the range, the same days


def test_subdivision_code_and_support():
    assert sources.subdivision_code("DE", "DE-NW") == "NW"
    assert sources.subdivision_code("DE", "NW") == "NW"
    assert sources.subdivision_code("DE", None) is None
    assert "NW" in sources.supported_subdivisions("DE")
    assert sources.supports_country("DE") and not sources.supports_country("XX")
    assert sources.supported_subdivisions("XX") == []


def test_year_span_and_build_calendar():
    assert sources.year_span(d("2026-09-29")) == (d("2025-01-01"), d("2028-12-31"))
    school = sources.school_holidays_from_periods(
        [SchoolHolidayPeriod(d("2026-10-05"), d("2026-10-16"), "Autumn")], d("2026-01-01"), d("2027-12-31"), "src")
    calendar = sources.build_calendar("DE", "DE-NW", d("2026-09-29"), school_holidays=school)
    assert default_day(Role.PUPIL, d("2026-10-06"), calendar).reason is Reason.SCHOOL_HOLIDAY
    assert default_day(Role.ADULT, d("2025-01-01"), calendar).reason is Reason.PUBLIC_HOLIDAY   # previous year kept
    assert default_day(Role.PUPIL, d("2028-05-02"), calendar).reason is Reason.UNKNOWN           # beyond known_to
    assert calendar.school_holidays.attribution == "src"


# --- storage round trip --------------------------------------------------------------

@pytest.fixture
def data() -> storage.StoredData:
    return storage.StoredData(
        residents={
            "p_anna": Resident("p_anna", "A", History((Step(d("2010-01-01"), Role.ADULT),)), 0,
                               History((Step(d("2026-10-01"), frozenset({4, 5, 6})),))),
            "p_clara": Resident("p_clara", "C", History((Step(d("2010-01-01"), Role.PUPIL),
                                                          Step(d("2027-08-01"), Role.ADULT))), 1),
        },
        rooms={"a_bedroom": Room("a_bedroom", History((Step(d("2010-01-01"), frozenset({"p_anna"})),
                                                        Step(d("2027-03-01"), frozenset({"p_anna", "p_clara"})))),
                                 CombineRule.WORKDAY_WINS, CombineRule.WORKDAY_WINS)},
        exceptions={d("2026-10-10"): {"p_anna": DayType.WORKDAY}, d("2026-10-20"): {"p_clara": DayType.DAY_OFF}},
        house_residents=History((Step(d("2026-10-01"), frozenset({"p_anna"})),)),
        school_holidays={"openholidays:DE-NW": storage.SchoolHolidayCache(
            "openholidays:DE-NW", (SchoolHolidayPeriod(d("2026-10-05"), d("2026-10-16"), "Autumn"),),
            d("2026-01-01"), d("2027-12-31"), dt.datetime(2026, 9, 29, 21, 0, tzinfo=dt.UTC), 0)},
    )


def test_round_trip_is_lossless(data):
    raw = storage.to_dict(data)
    assert raw["version"] == storage.DATA_VERSION
    assert storage.from_dict(raw) == data
    # JSON-compatible: only str keys and plain values
    import json
    assert storage.from_dict(json.loads(json.dumps(raw))) == data


def test_serialized_form_is_readable_and_sorted(data):
    raw = storage.to_dict(data)
    assert raw["residents"]["p_clara"]["roles"] == [
        {"valid_from": "2010-01-01", "value": "pupil"}, {"valid_from": "2027-08-01", "value": "adult"}]
    assert raw["rooms"]["a_bedroom"]["residents"][1]["value"] == ["p_anna", "p_clara"]
    assert raw["exceptions"] == {"2026-10-10": {"p_anna": "workday"}, "2026-10-20": {"p_clara": "day_off"}}
    assert raw["residents"]["p_anna"]["off_weekdays"] == [{"valid_from": "2026-10-01", "value": [4, 5, 6]}]
    assert raw["house"] == {"residents": [{"valid_from": "2026-10-01", "value": ["p_anna"]}]}
    assert raw["school_holidays"]["openholidays:DE-NW"]["fetched_at"] == "2026-09-29T21:00:00+00:00"


def test_empty_and_missing_data():
    assert storage.from_dict(None) == storage.StoredData()
    assert storage.from_dict({}) == storage.StoredData()
    minimal = storage.from_dict({"version": 1, "residents": {"p": {"roles": []}}})
    assert minimal.residents["p"].short_name == "" and minimal.residents["p"].role_on(d("2026-01-01")) is None
    assert storage.from_dict({"version": 1, "exceptions": {"2026-01-01": {}}}).exceptions == {}


def test_older_data_reads_as_the_current_version():
    old = {"version": 1, "residents": {"p": {"short_name": "P", "order": 0, "roles": [{"valid_from": "2010-01-01", "value": "adult"}]}}}
    data = storage.from_dict(old)
    assert data.residents["p"].weekend_on(d("2026-01-01")) is None and data.house_residents.steps == ()
    assert storage.to_dict(data)["version"] == storage.DATA_VERSION == 3
    v2 = {"version": 2, "residents": {"p": {"short_name": "P", "order": 0, "roles": [{"valid_from": "2010-01-01", "value": "adult"}],
                                            "off_weekdays": [{"valid_from": "2026-09-28", "value": [4]}]}},
          "house": {"residents": [{"valid_from": "2026-10-05", "value": ["p"]}]}}
    data = storage.from_dict(v2)
    assert data.residents["p"].weekend_on(d("2026-10-01")) == frozenset({4})
    assert data.house_residents.value_on(d("2026-10-05")) == frozenset({"p"})
    # the single cache of version 2 waits under a placeholder key until the coordinator knows the configuration
    v2["school_holidays"] = {"source": "openholidays", "periods": [], "known_from": "2026-01-01", "known_to": "2026-12-31",
                             "fetched_at": "2026-09-29T21:00:00+00:00", "failures": 0}
    data = storage.from_dict(v2)
    assert set(data.school_holidays) == {storage.INSTALLATION_KEY}
    assert data.school_holidays[storage.INSTALLATION_KEY].source == "openholidays"


def test_default_steps_are_stored_as_null_and_read_back():
    """Version 3: a step back to the household default is kept in the history (#11)."""
    from custom_components.werktage.rules import History, Resident, Role, Step
    anna = Resident("p", "P", History((Step(d("2010-01-01"), Role.ADULT),)),
                    off_weekdays=History((Step(d("2026-09-28"), frozenset({4})), Step(d("2026-10-05"), None))))
    data = storage.StoredData({"p": anna}, house_residents=History((Step(d("2026-10-05"), frozenset({"p"})),
                                                                     Step(d("2026-10-12"), None))))
    raw = storage.to_dict(data)
    assert raw["residents"]["p"]["off_weekdays"][1] == {"valid_from": "2026-10-05", "value": None}
    assert raw["house"]["residents"][1] == {"valid_from": "2026-10-12", "value": None}
    back = storage.from_dict(raw)
    assert back == data
    assert back.residents["p"].weekend_on(d("2026-10-02")) == frozenset({4})      # the past keeps the pattern
    assert back.residents["p"].weekend_on(d("2026-10-09")) is None                # household weekend again
    assert back.house_residents.value_on(d("2026-10-12")) is None


def test_newer_version_is_refused():
    with pytest.raises(ValueError):
        storage.from_dict({"version": storage.DATA_VERSION + 1})


def test_supported_countries_are_two_letter_codes_only():
    countries = sources.supported_countries()
    assert "DE" in countries and "LU" in countries and all(len(code) == 2 for code in countries)


def test_personal_calendars_and_their_days_round_trip():
    """#2: calendar settings per resident and what the calendars said survive the store."""
    from custom_components.werktage.rules import History, Resident, Role, Step
    anna = Resident("p", "P", History((Step(d("2010-01-01"), Role.ADULT),)), days_off_calendar="calendar.anna",
                    workdays_calendar="calendar.shifts", calendar_keyword="Urlaub")
    cache = storage.CalendarDaysCache((d("2026-10-07"), d("2026-10-08")), (d("2026-10-10"),), d("2025-10-01"),
                                      d("2027-11-05"), dt.datetime(2026, 10, 1, 3, 30, tzinfo=dt.UTC))
    data = storage.StoredData({"p": anna}, calendar_days={"p": cache})
    raw = storage.to_dict(data)
    assert raw["residents"]["p"]["days_off_calendar"] == "calendar.anna" and raw["calendar_days"]["p"]["workdays"] == ["2026-10-10"]
    assert storage.from_dict(raw) == data
    assert storage.from_dict({"version": 3, "residents": {"p": {"roles": []}}}).calendar_days == {}
