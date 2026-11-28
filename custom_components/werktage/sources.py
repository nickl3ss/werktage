"""Data sources feeding the rules: public holidays (offline) and school holidays (cached).

Public holidays come from the ``holidays`` library that Home Assistant ships
for its ``workday`` and ``holiday`` integrations. School holidays arrive from
outside (OpenHolidays API or a calendar entity) and are kept here as plain
periods, so this module needs no network and no Home Assistant.
"""
from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import holidays as holidays_lib

from .const import SOURCE_CALENDAR, SOURCE_NONE, SOURCE_OPENHOLIDAYS
from .rules import DEFAULT_WEEKEND, Calendar, SchoolHolidays

YEARS_BACK = 1      # public holidays are computed from January of last year …
YEARS_AHEAD = 2     # … to December of the year after next

_SCRIPT_REGIONS = {"hans": "cn", "hant": "tw"}   # Home Assistant names Chinese by script, the library by region
_LANGUAGE_ALIASES = {"nb": "no", "nn": "no"}      # Home Assistant has Bokmål and Nynorsk, the library one Norwegian


def year_span(today: dt.date) -> tuple[dt.date, dt.date]:
    """The date range the integration keeps data for (specification section 4)."""
    return dt.date(today.year - YEARS_BACK, 1, 1), dt.date(today.year + YEARS_AHEAD, 12, 31)


def fetch_span(today: dt.date) -> tuple[dt.date, dt.date]:
    """The three calendar years fetched every month: this year and the two after.

    Earlier years stay in the cache from former fetches; they no longer change.
    """
    return dt.date(today.year, 1, 1), dt.date(today.year + YEARS_AHEAD, 12, 31)


def holiday_language(language: str | None, supported: Sequence[str], default: str | None) -> str | None:
    """The code the ``holidays`` library should name a country's holidays in (#33).

    Home Assistant speaks BCP 47 (``en``, ``en-GB``, ``pt-BR``, ``zh-Hant``); the
    library has codes of its own per country (``de``, ``en_US``, ``pt_BR``,
    ``zh_TW``). An exact match wins, then the country's default language if
    it is the same language (``zh-Hant`` in Hong Kong is ``zh_HK``, ``en`` in
    St Vincent ``en_VC``), then the same language of another region, else the
    country's default language. Never an unsupported code: for one, the
    library lets gettext choose by ``LANG`` and ``LC_*`` of the process.
    """
    if language:
        primary, _, rest = language.replace("-", "_").lower().partition("_")
        primary = _LANGUAGE_ALIASES.get(primary, primary)
        wanted = f"{primary}_{_SCRIPT_REGIONS.get(rest, rest)}" if rest else primary
        by_lower = {code.lower(): code for code in supported}
        if wanted in by_lower:
            return by_lower[wanted]
        for code in (default, *supported):
            if code and code.lower().partition("_")[0] == primary:
                return code
    return default


def public_holidays(country: str, subdivision: str | None, years: Iterable[int],
                    language: str | None = None) -> dict[dt.date, str]:
    """Public holidays of a country/subdivision by date, named in ``language`` where the library has it.

    ``subdivision`` is the bare code the ``holidays`` library uses (``"NW"``),
    not the ISO form (``"DE-NW"``); ``subdivision_code`` converts. ``language``
    is Home Assistant's code; ``holiday_language`` picks the library's, so the
    names never depend on the locale of the process.
    """
    country_table = holidays_lib.country_holidays(country)   # no years yet: nothing is computed
    code = holiday_language(language, country_table.supported_languages, country_table.default_language)
    table = holidays_lib.country_holidays(country, subdiv=subdivision or None, years=list(years), language=code)
    return {day: str(name) for day, name in sorted(table.items())}


def public_holiday_names(country: str, subdivision: str | None, years: Iterable[int],
                         language: str | None = None) -> tuple[dict[dt.date, str], dict[dt.date, str]]:
    """The public holidays twice: named in ``language`` (shown) and in the country's own language.

    A holiday removed by part of its name matches either (#33): an entry keeps
    working when the shown names change language, and it may be written in
    the language the installation shows.
    """
    years = list(years)
    return public_holidays(country, subdivision, years, language), public_holidays(country, subdivision, years)


def subdivision_code(country: str, iso_subdivision: str | None) -> str | None:
    """``"DE-NW"`` → ``"NW"`` for the ``holidays`` library; ``None`` stays ``None``."""
    if not iso_subdivision:
        return None
    prefix = f"{country}-"
    return iso_subdivision[len(prefix):] if iso_subdivision.startswith(prefix) else iso_subdivision


def supported_subdivisions(country: str) -> list[str]:
    """Subdivision codes the ``holidays`` library knows for a country (bare form)."""
    try:
        return list(holidays_lib.country_holidays(country).subdivisions)
    except NotImplementedError:
        return []


def subdivision_names(country: str) -> dict[str, str]:
    """Bare code → display name, as the ``workday`` integration shows them; code if no name is known."""
    try:
        table = holidays_lib.country_holidays(country)
    except NotImplementedError:
        return {}
    aliases = table.get_subdivision_aliases() if table.subdivisions_aliases else {}
    return {code: ", ".join(aliases.get(code) or []) or code for code in table.subdivisions}


def supported_countries() -> list[str]:
    """ISO 3166-1 alpha-2 codes the ``holidays`` library supports (it also lists the alpha-3 aliases)."""
    return sorted(code for code in holidays_lib.list_supported_countries(include_aliases=False) if len(code) == 2)


def supports_country(country: str) -> bool:
    return country in holidays_lib.list_supported_countries()


@dataclass(frozen=True, slots=True)
class SchoolHolidayPeriod:
    start: dt.date
    end: dt.date
    name: str

    def as_dict(self) -> dict[str, str]:
        return {"start": self.start.isoformat(), "end": self.end.isoformat(), "name": self.name}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> SchoolHolidayPeriod:
        return cls(dt.date.fromisoformat(data["start"]), dt.date.fromisoformat(data["end"]), str(data["name"]))


_REGION = re.compile(r"^[A-Z]{2}(-[A-Z0-9]{1,3})?$")


def make_source_key(source: str, parameter: str | None) -> str:
    """``openholidays`` + ``DE-NW`` → ``openholidays:DE-NW``; ``calendar`` + entity id → ``calendar:<id>``;
    else ``none``.

    A key names one school holiday source completely; the installation has one, a
    resident may have another (#1). Caches are kept per key.
    """
    if source in (SOURCE_OPENHOLIDAYS, SOURCE_CALENDAR) and parameter:
        return f"{source}:{parameter}"
    return SOURCE_NONE


def parse_source_key(key: str) -> tuple[str, str | None]:
    source, _, parameter = key.partition(":")
    return source, (parameter or None)


def is_region_code(code: str) -> bool:
    """``DE`` or ``DE-NW``: a supported country, optionally with a subdivision."""
    return bool(_REGION.match(code)) and code[:2] in supported_countries()


def school_holidays_from_periods(periods: Sequence[SchoolHolidayPeriod], known_from: dt.date,
                                 known_to: dt.date, attribution: str | None) -> SchoolHolidays:
    return SchoolHolidays(tuple((p.start, p.end, p.name) for p in periods), known_from, known_to, attribution)


def build_calendar(country: str, subdivision: str | None, today: dt.date, *,
                   school_holidays: SchoolHolidays, weekend: frozenset[int] = DEFAULT_WEEKEND,
                   language: str | None = None) -> Calendar:
    """The calendar for the rules: public holidays for the kept year span plus school holidays."""
    first, last = year_span(today)
    return Calendar(
        public_holidays=public_holidays(country, subdivision_code(country, subdivision),
                                        range(first.year, last.year + 1), language),
        school_holidays=school_holidays,
        weekend=weekend,
    )
