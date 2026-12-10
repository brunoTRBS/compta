from src.logic.wording import (
    earned_or_cost,
    eur,
    gained_or_lost,
    month_name,
    more_or_less,
    percent_change,
)


def test_eur_rounds_and_never_shows_a_sign():
    assert eur(1480.4) == "1 480 €"
    assert eur(-220.0) == "220 €"
    assert eur(0) == "0 €"


def test_gained_or_lost_uses_words_instead_of_a_minus():
    assert gained_or_lost(160) == "160 € gagnés"
    assert gained_or_lost(-220) == "220 € perdus"
    assert gained_or_lost(0.4) == "ni gagné ni perdu"


def test_more_or_less():
    assert more_or_less(160) == "160 € de plus"
    assert more_or_less(-10) == "10 € de moins"
    assert more_or_less(0) == "pareil"


def test_earned_or_cost():
    assert earned_or_cost(2400) == "a rapporté 2 400 €"
    assert earned_or_cost(-120) == "a coûté 120 €"


def test_percent_change():
    assert percent_change(47.4) == "+ 47 %"
    assert percent_change(-24.0) == "− 24 %"
    assert percent_change(3.0) == "stable"
    assert percent_change(None) == "nouveau"


def test_month_name():
    assert month_name(11) == "novembre"
    assert month_name(8, capitalize=True) == "Août"
