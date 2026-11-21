"""The Frame form rules (spec 04 FRM-02 to FRM-05, story F1; M4 plan DR-4). Synthetic data only."""

import pytest

from frame.inputs import KPI_MESSAGE, FormRefused, kpi_refusal, validate_form
from frame.models import FrameInputs

GOOD = FrameInputs(
    exercise_about="Look at the loan flow.", who_for=["Borrower"], kpis=["Turnaround"]
)


@pytest.mark.parametrize(
    "kpi",
    [
        "Cost down 12%",
        "4 days",
        "< 2h",
        "$5k",
        "USD 40",
        "40 EUR",
        "12 percent",
        "3 per cent",
        "2 hours",
        "5d",
        "1.5k",
        "≥ 90",
        # Known false positives of a heuristic: a number then a unit letter. The Help says so.
        "3D printing",
        "3M supplier",
        "4K video",
    ],
)
def test_F1_a_kpi_that_holds_a_figure_is_refused(kpi: str) -> None:
    assert kpi_refusal(kpi) == KPI_MESSAGE


@pytest.mark.parametrize(
    "kpi",
    [
        "ISO 45001 compliance",
        "Tier 1 supplier lead time",
        "24/7 coverage",
        "5S audit",
        "Permit turnaround",
        "Phase 2 handover",
        "Cost down 12",
        "٤ days",  # a digit of another script is not read as a figure, here or on the screen
    ],
)
def test_F1_a_name_with_an_identifier_or_a_bare_number_is_accepted(kpi: str) -> None:
    assert kpi_refusal(kpi) is None


def test_F1_the_form_is_cleaned_and_who_it_is_for_is_optional() -> None:
    name, industry, inputs = validate_form(
        "generate",
        "  Equipment   loans ",
        " Manufacturing ",
        FrameInputs(exercise_about="  About  ", who_for=[], kpis=[" A  b ", "a b", ""]),
    )
    assert (name, industry) == ("Equipment loans", "Manufacturing")
    assert inputs.exercise_about == "About"
    assert inputs.who_for == []
    assert inputs.kpis == ["A b"]  # trimmed, spaces collapsed, a repeat dropped, a blank dropped


@pytest.mark.parametrize(
    ("field", "name", "industry", "about"),
    [
        ("name", " ", "Manufacturing", "About"),
        ("industry", "Name", "", "About"),
        ("exercise_about", "Name", "Manufacturing", "   "),
    ],
)
def test_F1_a_required_field_left_empty_is_refused_naming_the_field(
    field: str, name: str, industry: str, about: str
) -> None:
    with pytest.raises(FormRefused) as refused:
        validate_form("generate", name, industry, FrameInputs(exercise_about=about))
    assert refused.value.field == field
    assert "Nothing was saved" in str(refused.value)


def test_F1_import_mode_needs_only_a_name_and_an_industry_and_keeps_no_generate_fields() -> None:
    _, _, inputs = validate_form("import", "Name", "Industry", GOOD)
    assert inputs == FrameInputs()


def test_F1_a_kpi_with_a_figure_refuses_the_whole_form_and_says_nothing_was_saved() -> None:
    with pytest.raises(FormRefused) as refused:
        validate_form("generate", "N", "I", FrameInputs(exercise_about="A", kpis=["Cost down 12%"]))
    assert refused.value.field == "kpis"
    assert str(refused.value).startswith(KPI_MESSAGE)
    assert "Nothing was saved" in str(refused.value)


def test_F1_text_that_is_too_long_or_not_printable_is_refused() -> None:
    with pytest.raises(FormRefused, match="longer than 120"):
        validate_form("generate", "x" * 121, "I", GOOD)
    with pytest.raises(FormRefused, match="cannot be shown"):
        validate_form("generate", "N", "I", FrameInputs(exercise_about="a\x00b"))
    with pytest.raises(FormRefused, match="more than 30"):
        validate_form(
            "generate",
            "N",
            "I",
            FrameInputs(exercise_about="A", who_for=[f"r{i}" for i in range(31)]),
        )
