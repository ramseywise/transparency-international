# Delegates study: public tables

Version 3, written 2026-12-24 by `src/ti/studies/unfccc_delegates/report/public_tables.py` (model: claude-fable-5-2). PROVISIONAL: not approved by the lead researcher, not checked by a second reader. Definitions: `docs/unfccc-delegates/decisions.md`, rows of 2026-12-23 and 2026-12-24.

## delegates_cop28.csv, delegates_cop29.csv, delegates_cop30.csv, delegates_cop31.csv

One row per person on the Parties and Party overflow sheets, each person once per conference: COP28 43,919; COP29 26,769; COP30 16,503; COP31 28,467.

- `Nominated by` to `Relation`: the list as UNFCCC published it. `sheet` and `sheet_row` give the row. The only change: an e-mail address is replaced by `[e-mail removed]`.
- Every column after `Relation` was added by the study. None was stated by the delegate.
- `org_id` points to `organisations.csv`, where the name, spellings, pages and quotes are. A few `org_id` have no row there (see below).
- `kind`, `kind_how`, `kind_confidence`: the kind of body, the method and the confidence.
- `business_sector`, `sector_code`, `sector_name`, `sector_how`: for businesses. `NaN` = not a business, `null` = a business with no sector found.
- `energy_category`, `energy_confidence`: fossil link (tier 1 or 2), renewables named only, no link found, proposed neither, or `open: not settled`.
- A fossil link is shown only at confidence high, and only once the lead researcher has approved this version of the tables (a row in the decision log). This version is not approved, so no fossil link is shown: each reads `open: not settled`. `open: not settled` covers everything not decided: no result yet, a result waiting for review or approval, a draft. It says nothing about the organisation either way.
- COP28 to COP30: the values are those of the COP31 organisation with the same name (`match_how`). They were not checked again for that year, and an organisation can change. Blank = no match, so nothing is known; it does not mean no link.

## organisations.csv

9,893 organisations, one row each.

- `entity`: a clean name for display. `entity_how` says what was changed; `organisation_as_identified` keeps the text it came from. `spellings`: every form found on the lists, separated by ` | `.
- `kind_url`, `kind_quote`, `sector_url`, `fossil_url`, `fossil_quote`, `tier_url`, `tier_quote`: the pages and exact words on file. Several are separated by ` | `. Quotes were stored at look-up time.
- `rows_disagree`: the organisation had several rows at COP31 that differ in these columns; all values are given.
- 0 organisations carry a fossil link here. For `open: not settled` the sector, the fossil pages and the count of sources are left out.
- `cop28_party` ... `cop31_other_sheets`: delegates matched to the organisation by name. `observer`: sheets for observer States, UN bodies, agencies, intergovernmental and non-governmental organisations. `other_sheets`: media, global climate action, host country guests, invitees, temporary passes.
- Matching across years is possible for 4,780 organisations (`matched_across_years`). For the others those cells are blank: not matched, which is not the same as not there.
- A 0 means no row matched the spellings on file. Another spelling would not be found.
- Left out: 11 (contains a delegate's name); 76 (held key); 29 (reads like a person).
