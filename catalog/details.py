import re

from catalog import rules

REQUIRED = rules.load("required_fields")


def missing(data):
    return [field for field in REQUIRED if not data.get(field)]


def clean(field, value):
    value = value.strip()
    if field == "country_of_origin":
        return rules.country(value)
    return "" if re.search(r"(?i)\b(see|check|refer to)\b.*\blabel\b", value) else value


def fill(data, answers):
    changed = {f: clean(f, answers.get(f, "")) for f in missing(data)}
    changed = {f: v for f, v in changed.items() if v}
    return {**data, **changed}, changed
