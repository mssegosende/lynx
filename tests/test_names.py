import pytest

from lynx.names import BUSINESS, PERSON, names_match, recipient_kind, resolve_recipients


def test_middle_initial_is_ignored_when_comparing():
    assert names_match("ANA M LOPEZ", "ANA LOPEZ")
    assert names_match("VICTOR J. HALE", "V HALE")


def test_middle_initial_variants_resolve_to_one_recipient():
    resolutions = resolve_recipients(["VICTOR HALE", "V HALE", "VICTOR J HALE"])

    assert {resolution.name for resolution in resolutions.values()} == {"VICTOR HALE"}
    assert not any(resolution.is_ambiguous for resolution in resolutions.values())


def test_abbreviation_matching_one_recipient_is_merged():
    resolution = resolve_recipients(["NINA PRICE", "N PRICE"])["N PRICE"]

    assert resolution.name == "NINA PRICE"
    assert not resolution.is_ambiguous


def test_two_recipients_with_same_initial_are_not_merged():
    resolutions = resolve_recipients(["LUCAS BRENNAN", "LUCIA BARROS"])

    assert resolutions["LUCAS BRENNAN"].name == "LUCAS BRENNAN"
    assert resolutions["LUCIA BARROS"].name == "LUCIA BARROS"
    assert not names_match("LUCAS BRENNAN", "LUCIA BARROS")


def test_abbreviation_matching_two_recipients_is_ambiguous():
    resolution = resolve_recipients(["LUCAS BRENNAN", "LUCIA BARROS", "LU B"])["LU B"]

    assert resolution.is_ambiguous


def test_ambiguous_name_keeps_all_candidates():
    resolution = resolve_recipients(["LUCAS BRENNAN", "LUCIA BARROS", "LU B"])["LU B"]

    assert resolution.candidates == ("LUCAS BRENNAN", "LUCIA BARROS")


def test_ambiguous_name_is_never_resolved_to_longest_variant():
    resolution = resolve_recipients(["LUCAS BRENNAN", "LUCIA BARROS", "LU B"])["LU B"]

    assert resolution.name == "LU B"
    assert resolution.name not in resolution.candidates


def test_shared_last_name_is_not_the_same_person():
    assert not names_match("ELLA PRICE", "NINA PRICE")


def test_single_word_name_is_not_merged_with_full_name():
    assert not names_match("NINA", "NINA PRICE")


@pytest.mark.parametrize(
    "name",
    ["HILLSIDE COMMUNITY HALL", "NADIA ROSS LLC", "TOMAS IBARRA CONSTRUCTION", "HARBOR VIEW TRAVEL LLC"],
)
def test_merchant_that_looks_like_a_person_is_not_a_person_recipient(name):
    assert recipient_kind(name) == BUSINESS


@pytest.mark.parametrize("name", ["GRACE HALL", "MAYA CHURCH", "OWEN BANKS", "HOPE WELLS"])
def test_person_that_looks_like_a_merchant_stays_a_person(name):
    assert recipient_kind(name) == PERSON


def test_business_and_person_with_compatible_words_are_not_merged():
    assert not names_match("NADIA ROSS", "NADIA ROSS LLC")
    resolutions = resolve_recipients(["NADIA ROSS", "NADIA ROSS LLC", "N ROSS"])

    assert resolutions["N ROSS"].name == "NADIA ROSS"
    assert not resolutions["N ROSS"].is_ambiguous
