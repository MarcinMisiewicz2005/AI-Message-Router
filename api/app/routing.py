"""Stem matcher used as a constraint on send_email, not as a replacement for the agent."""

import re
from collections.abc import Iterable

from .departments import Department

_DIACRITICS = str.maketrans("ąćęłńóśźż", "acelnoszz")
_NON_LETTER = re.compile(r"[^a-z0-9]+")

# Distinctive stems, most specific first (security, payroll, resignation), then
# broader device wording. A later group does not override an earlier hit unless
# a boundary rule below says so. Needles are matched on folded text (no diacritics).
_SECURITY = (
    "phishing",
    "phish",
    "oszust",
    "malware",
    "ransomware",
    "wirus",
    "wyciek",
    "data leak",
    "fraudulent",
    "podejrzany mail",
    "podejrzany link",
    "podejrzana wiadomosc",
)
_PAYROLL = (
    "urlop",
    "wypoczynk",
    "dni wolne",
    "biore wolne",
    "wezme wolne",
    "l4",
    "zwolnieni",
    "zwolnienie",
    "chorobow",
    "delegacj",
    "wyjazd sluzb",
    "podroz sluzb",
    "pasek",
    "pask",
    "wynagrodz",
    "wyplat",
    "pensj",
    "nadgodzin",
    "zaswiadczen",
    "zatrudnieni",
    "pit11",
    "pit-11",
    "pit 11",
    " pit ",
    "zus",
    "lista plac",
    "czasu pracy",
    "ewidencj",
    "ojcowski",
    "macierzynsk",
    "wychowawcz",
    "okolicznosciow",
    "przed wyjazdem",
    "dwa dni do klienta",
)
_CAREER = (
    "rekrut",
    "aplikow",
    "kandydat",
    "na stanowisk",
    " cv ",
    "curriculum",
    "onboarding",
    "offboarding",
    "wdrozyc",
    "wdrozeni",
    "aneks",
    "umowa o prac",
    "umowe o prac",
    "umowy o prac",
    "mobbing",
    "molest",
    "nierowne trakt",
    "podwyz",
    "awans",
    "wypowiedzen",
    "rezygnac",
    "odejsc z",
    "odejde z",
    "benefit",
    "multisport",
    "karta sport",
    "szkoleni",
    "ocen roczn",
    "ocena roczn",
    "ocena pracown",
    "konflikt w zespole",
    "relacje w zespole",
    "silown",
    "etatu",
    "brakuje nam osoby",
)
_OFFICE = (
    "klimatyz",
    "ogrzew",
    "kran",
    "lazienk",
    "toalet",
    "ekspres",
    "kawa w",
    "kawy w",
    "parking",
    "oswietlen",
    "zarowk",
    "mebl",
    "sprzatani",
    "zalana",
    "zalanie",
    "zalan",
    "cieknie",
    "recepcj",
    "catering",
    "karta parking",
    "klucz do biur",
    "za goraco",
    "za zimno",
    "faktur",
    "ksiegow",
    "krzesl",
    "fotel",
)
_INFRA = (
    "vpn",
    "serwer",
    "bazie danych",
    "baza danych",
    "bazie produkcyj",
    "baza produkcyj",
    "database",
    "uprawnien",
    "licencj",
    "repozytor",
    "gitlab",
    "github",
    " git ",
    "jira",
    "confluence",
    "produkcyjn",
    "infrastruktur",
    "sieci firmow",
    "siec firmow",
    "firewall",
    "active directory",
    "backup",
    "kopia zapasow",
    "certyfikat ssl",
    "host ",
    "wirtualk",
    "dewelopersk",
)
_DEVICE = (
    "komputer",
    "laptop",
    "drukark",
    "monitor",
    "excel",
    "outlook",
    "teams",
    "myszk",
    "klawiatur",
    "zalogow",
    "zablokowan",
    "reset hasl",
    "reset hasla",
    "zgubil hasl",
    "zgubilem hasl",
    "zapomnial",
    "hasla do",
    "haslo do",
    "haslach",
    "aplikacj",
    "sluchawk",
    "kamery",
    "kamerki",
    "kamere",
    "windowsa",
    "windowsie",
    "nie wlacza",
)

# First matching bucket wins when the boundary rules do not apply.
_GROUPS: tuple[tuple[Department, tuple[str, ...]], ...] = (
    (Department.IT, _SECURITY),
    (Department.KADRY, _PAYROLL),
    (Department.HUMAN_RESOURCES, _CAREER),
    (Department.OTHER, _OFFICE),
    (Department.IT, _INFRA),
    (Department.HELP_DESK, _DEVICE),
)


def _fold(value: str) -> str:
    # Lowercase, strip Polish diacritics, keep letters as space-padded tokens.
    padded = f" {value.lower().translate(_DIACRITICS)} "
    return _NON_LETTER.sub(" ", padded)


def _hits(folded: str, needles: Iterable[str]) -> bool:
    for needle in needles:
        token = needle.strip()
        if len(token) <= 3 and " " not in token:
            # Short tokens ("l4", "pit") must match as whole words.
            if f" {token} " in folded:
                return True
        elif token in folded:
            return True
    return False


def _matched(folded: str) -> set[Department]:
    found: set[Department] = set()
    for department, needles in _GROUPS:
        if _hits(folded, needles):
            found.add(department)
    return found


def constrained_department(message: str) -> Department | None:
    """Return the department when the request matches a disambiguating signal.

    Unrecognised wording is left to the model. The result is a constraint, not a
    replacement for the agent: the tool still has to be called.
    """
    folded = _fold(message)
    found = _matched(folded)
    if not found:
        return None

    # Security incidents mention mail clients and passwords; they still belong to IT.
    if Department.IT in found and _hits(folded, _SECURITY):
        return Department.IT
    # "po urlopie nie moge sie zalogowac" is a laptop problem, not a leave request.
    if Department.KADRY in found and Department.HELP_DESK in found:
        if _hits(
            folded,
            ("zalogow", "zablokowan", "nie wlacza", "reset hasl", "zapomnial", "haslach"),
        ):
            return Department.HELP_DESK
        return Department.KADRY
    # urlop szkoleniowy stays payroll; a raise or a resignation is HR.
    if Department.KADRY in found and Department.HUMAN_RESOURCES in found:
        if _hits(
            folded,
            (
                "wypowiedzen",
                "rezygnac",
                "odejsc z",
                "odejde z",
                "podwyz",
                "awans",
                "rekrut",
                "aplikow",
                " cv ",
                "mobbing",
                "aneks",
                "umowa o prac",
                "umowe o prac",
                "silown",
                "etatu",
                "brakuje nam osoby",
            ),
        ):
            return Department.HUMAN_RESOURCES
        return Department.KADRY
    # A broken radiator is facilities, not first-line IT support.
    if Department.OTHER in found and Department.HELP_DESK in found:
        if _hits(folded, _OFFICE):
            return Department.OTHER
        return Department.HELP_DESK
    # VPN, git and servers beat a password reset on the same sentence.
    if Department.IT in found and Department.HELP_DESK in found:
        if _hits(folded, _INFRA):
            return Department.IT
        return Department.HELP_DESK

    # One bucket, or a mix with no dedicated rule: _GROUPS order decides.
    for department, _needles in _GROUPS:
        if department in found:
            return department
    return None
