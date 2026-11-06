import re
from dataclasses import dataclass

PERSON = "person"
BUSINESS = "business"

LEGAL_SUFFIXES = {"LLC", "INC", "CO", "CORP", "LTD", "LLP", "PLLC"}

ORGANIZATION_WORDS = {
    "ASSOCIATION", "ASSN", "BANK", "CAFE", "CENTER", "CTR", "CLINIC", "CLUB", "COMMUNITY",
    "CONSTRUCTION", "FOUNDATION", "GROUP", "HOA", "INSURANCE", "MARKET", "PHARMACY", "PLUMBING",
    "REPAIR", "RESTAURANT", "SERVICE", "SERVICES", "SHOP", "STORE", "TRAVEL", "TRUST",
}

NON_NAME_CHARACTERS = re.compile(r"[^\w\s']")


@dataclass(frozen=True)
class Resolution:
    name: str
    candidates: tuple
    is_ambiguous: bool
    kind: str


def name_words(name):
    return NON_NAME_CHARACTERS.sub(" ", name.upper()).split()


def recipient_kind(name):
    words = set(name_words(name))
    if words & (LEGAL_SUFFIXES | ORGANIZATION_WORDS):
        return BUSINESS
    return PERSON


def comparable_words(name):
    words = name_words(name)
    if len(words) <= 2 or recipient_kind(name) == BUSINESS:
        return tuple(words)
    inner_words = [word for word in words[1:-1] if len(word) > 1]
    return (words[0], *inner_words, words[-1])


def comparable_name(name):
    return " ".join(comparable_words(name))


def names_match(name, other_name):
    if recipient_kind(name) != recipient_kind(other_name):
        return False

    words = comparable_words(name)
    other_words = comparable_words(other_name)
    if len(words) != len(other_words):
        return False

    return all(word.startswith(other) or other.startswith(word) for word, other in zip(words, other_words))


def is_more_complete(name, other_name):
    words = comparable_words(name)
    other_words = comparable_words(other_name)
    return words != other_words and all(len(word) >= len(other) for word, other in zip(words, other_words))


def find_identities(forms):
    return [
        form
        for form in forms
        if not any(names_match(form, other) and is_more_complete(other, form) for other in forms)
    ]


def resolve_recipients(raw_names):
    form_by_name = {raw_name: comparable_name(raw_name) for raw_name in raw_names}
    identities = find_identities(sorted(set(form_by_name.values())))

    resolutions = {}
    for raw_name, form in form_by_name.items():
        kind = recipient_kind(raw_name)
        if form in identities:
            resolutions[raw_name] = Resolution(form, (form,), False, kind)
            continue

        candidates = tuple(sorted(identity for identity in identities if names_match(form, identity)))
        if len(candidates) == 1:
            resolutions[raw_name] = Resolution(candidates[0], candidates, False, kind)
        else:
            resolutions[raw_name] = Resolution(form, candidates, True, kind)

    return resolutions
