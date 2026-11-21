"""The Frame form's rules (spec 04 FRM-02 to FRM-05; M4 plan DR-4).

Every refusal says what is wrong and that nothing was saved, and never repeats the refused text
back beyond what the user typed into the same field.

KPI names, not figures (FRM-04, DR-4). The rule is a HEURISTIC and the Help text says so. A KPI is
refused when it holds a percent sign, a currency symbol or code beside a number, a comparator beside
a number, or a number attached to a time unit or a magnitude suffix. An identifier or a bare number
inside a name is accepted ("ISO 45001 compliance", "Tier 1 supplier lead time", "24/7 coverage",
"5S audit"). "Cost down 12" is accepted too, because it cannot be told from "Tier 1". The real
control
is the label "Names only, no figures" and that no KPI value is ever stored as a figure.
"""

import re
from typing import Final

from frame.models import FormMode, FrameInputs

MAX_NAME_CHARS: Final = 120
MAX_TEXT_CHARS: Final = 4000
MAX_TAGS: Final = 30
MAX_TAG_CHARS: Final = 120

KPI_MESSAGE: Final = (
    "KPIs are names only. Remove the figure and add the name, for example Permit turnaround."
)

_TIME_UNITS: Final = (
    "seconds?|secs?|minutes?|mins?|hours?|hrs?|h|days?|d|weeks?|wks?|months?|years?|yrs?"
)
_MAGNITUDES: Final = "k|m|bn|million|billion"
# ASCII digits only, so this and the screen's rule (which cannot read other scripts' digits) agree.
_NUMBER: Final = r"[0-9]+(?:[.,][0-9]+)*"
_CURRENCY_CODES: Final = "USD|EUR|GBP|INR|MYR"

_FIGURE_PATTERNS: Final = (
    re.compile(r"%|\bper\s*cent\b|\bpercent\b", re.IGNORECASE),
    re.compile(rf"[$€£¥₹]\s*{_NUMBER}|{_NUMBER}\s*[$€£¥₹]"),
    re.compile(
        rf"\b(?:{_CURRENCY_CODES})\b\s*{_NUMBER}|{_NUMBER}\s*\b(?:{_CURRENCY_CODES})\b",
        re.IGNORECASE,
    ),
    re.compile(rf"[<>≤≥=~]\s*{_NUMBER}|{_NUMBER}\s*[<>≤≥=~]"),
    re.compile(rf"{_NUMBER}\s*(?:{_TIME_UNITS}|{_MAGNITUDES})\b", re.IGNORECASE),
)


class FormRefused(Exception):
    """The form was refused. `field` names the field; the message says what is wrong and that
    nothing was saved."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def kpi_refusal(text: str) -> str | None:
    """The message to show when `text` looks like a figure, else None."""
    if any(pattern.search(text) for pattern in _FIGURE_PATTERNS):
        return KPI_MESSAGE
    return None


def _clean_text(field: str, value: str, label: str, *, limit: int, required: bool) -> str:
    cleaned = value.strip()
    if not cleaned:
        if required:
            raise FormRefused(field, f"Enter {label}. Nothing was saved.")
        return ""
    if len(cleaned) > limit:
        raise FormRefused(
            field,
            f"{label[0].upper()}{label[1:]} is longer than {limit} characters. Nothing was saved.",
        )
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in cleaned):
        raise FormRefused(
            field,
            f"{label[0].upper()}{label[1:]} has a character that cannot be shown. "
            "Nothing was saved.",
        )
    return cleaned


def _clean_tags(field: str, tags: list[str], label: str) -> list[str]:
    if len(tags) > MAX_TAGS:
        raise FormRefused(field, f"{label} has more than {MAX_TAGS} entries. Nothing was saved.")
    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        text = " ".join(tag.split())
        if not text:
            continue
        if len(text) > MAX_TAG_CHARS:
            raise FormRefused(
                field,
                f"An entry in {label} is longer than {MAX_TAG_CHARS} characters. "
                "Nothing was saved.",
            )
        if text.casefold() in seen:
            continue
        seen.add(text.casefold())
        cleaned.append(text)
    return cleaned


def validate_form(
    mode: FormMode, name: str, industry: str, inputs: FrameInputs
) -> tuple[str, str, FrameInputs]:
    """The cleaned name, industry and inputs, or FormRefused. Import mode needs only the name and
    the industry (FRM-05); the generate fields are not kept then."""
    clean_name = _clean_text(
        "name",
        " ".join(name.split()),
        "a name for the initiative",
        limit=MAX_NAME_CHARS,
        required=True,
    )
    clean_industry = _clean_text(
        "industry", " ".join(industry.split()), "an industry", limit=MAX_NAME_CHARS, required=True
    )
    if mode == "import":
        return clean_name, clean_industry, FrameInputs()
    about = _clean_text(
        "exercise_about",
        inputs.exercise_about,
        "what the exercise is about",
        limit=MAX_TEXT_CHARS,
        required=True,
    )
    context = _clean_text(
        "extra_context",
        inputs.extra_context,
        "the extra context",
        limit=MAX_TEXT_CHARS,
        required=False,
    )
    who_for = _clean_tags("who_for", inputs.who_for, "Who it is for")
    kpis = _clean_tags("kpis", inputs.kpis, "Current KPIs")
    for kpi in kpis:
        message = kpi_refusal(kpi)
        if message is not None:
            raise FormRefused("kpis", f"{message} Nothing was saved.")
    return (
        clean_name,
        clean_industry,
        FrameInputs(exercise_about=about, who_for=who_for, kpis=kpis, extra_context=context),
    )
