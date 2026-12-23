# Eval results

Written by `evals/run.py` on 2026-12-23. Counts only; no organisation or person is named. PROVISIONAL.

## lookup

The organisation look-up (`ti run lookup`), scored from its stored records. Nothing is sent anywhere.

```json
{
  "evidence": {
    "records": 4624,
    "quote on page": 2879,
    "could not open": 730,
    "no quote given": 725,
    "quote not on page": 290
  },
  "kind_vs_unfccc_register": {
    "matched": 77,
    "civil_society": 60,
    "unknown": 8,
    "another_kind": 9
  },
  "fossil_vs_expansion_list": {
    "matched": 23,
    "fossil_tier": 11,
    "unknown": 9,
    "none_found": 3
  },
  "expert": "no expert answers yet: the validation sample has not come back"
}
```

## rules

The name rules (`rules/name_rules.py`), scored on the UNFCCC register of admitted observers.

```json
{
  "names": 3710,
  "given_a_kind": 1172,
  "civil_constituency_given_a_kind": 1047,
  "of_those_civil_society": 939,
  "business_constituency_given_a_kind": 93,
  "of_those_by_kind": {
    "business_and_commercial": 62,
    "civil_society_and_other_non_state": 28,
    "public_sector": 2,
    "other": 1
  }
}
```

## library

Library search, scored on questions with a known answer (tests/fixtures/search-questions.json).

```json
{
  "eia": {
    "questions": 3,
    "first": 1,
    "first_five": 1
  },
  "unfccc": {
    "questions": 23,
    "first": 16,
    "first_five": 20
  }
}
```
