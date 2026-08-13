import pytest
from pydantic import ValidationError

from app.models import InsightRequest


@pytest.mark.parametrize("bad_input", ["123", "42", "007", "   ", "$$$", "!!!"])
def test_rejects_input_with_no_letters(bad_input):

    with pytest.raises(ValidationError):
        InsightRequest(company=bad_input)


@pytest.mark.parametrize(
    "good_input",
    ["Stripe", "3M", "7-Eleven", "23andMe", "Booking.com", "Bank of America"],
)
def test_accepts_real_company_names_even_with_digits_or_symbols(good_input):
    req = InsightRequest(company=good_input)
    assert req.company == good_input


def test_strips_surrounding_whitespace():
    req = InsightRequest(company="  Stripe  ")
    assert req.company == "Stripe"


def test_rejects_empty_string():
    with pytest.raises(ValidationError):
        InsightRequest(company="")
