"""Save an agent's returned record to the wave folder, straight from the agent's transcript, so
that the record is stored exactly as returned and never retyped. Also reports the tokens the
agent used, for the usage check against batch_plan.TOKENS_PER_ORG.

Run from the workspace root:
    PYTHONPATH=unfccc/src uv run python -I -m analysis.wave_save <wave> <evidence|classified|run2>
        <case> <transcript.output> <model>
Prints one line: the path written, the record's status, and the tokens used. Nothing else.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

from analysis import name_rules as N
from analysis.wave_inputs import BASE

FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.S)


def final_text(lines: list[str]) -> str:
    """The agent's final report: the message of its last SubagentHandback call if it made one,
    otherwise the text of the last assistant message that has any text."""
    text = next(_replies(lines), None)
    if text is None:
        raise ValueError("no text reply in the transcript")
    return text


def record_text(lines: list[str]) -> str:
    """The newest reply that holds a JSON record. From wave 2 batch 3 (decisions.md, 2026-11-26)
    an agent writes its record as a message and hands back one short line, so that 20 full
    records do not fill the main session's context."""
    for text in _replies(lines):
        try:
            parse(text)
            return text
        except ValueError:
            continue
    raise ValueError("no JSON record in the transcript: ask the agent for its record")


def _replies(lines: list[str]):
    """Each handback message and each assistant text, newest first."""
    for line in reversed(lines):
        o = json.loads(line)
        m = o.get("message")
        if not isinstance(m, dict) or m.get("role") != "assistant":
            continue
        content = m.get("content", [])
        if not isinstance(content, list):
            continue
        for c in reversed(content):
            if (isinstance(c, dict) and c.get("type") == "tool_use"
                    and c.get("name") == "SubagentHandback"
                    and isinstance(c.get("input"), dict)):
                yield str(c["input"].get("message", ""))
        texts = [c["text"] for c in content if isinstance(c, dict)
                 and c.get("type") == "text" and c.get("text", "").strip()]
        yield from reversed(texts)


def parse(text: str) -> dict:
    t = FENCE.sub("", text.strip())
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    return json.loads(t[start : end + 1])


REASONS = {
    "abstained": ("could be several entities", "nothing found"),
    "uncertain": ("match in doubt", "sources disagree"),
    "failed": ("search failed", "pages could not be reached"),
}
EVIDENCE_FIELDS = ("parent", "fossil_checks", "status_reason", "status_note", "pages_opened",
                   "activity", "fossil_search")   # the last two from wave 2 (decisions.md, 2026-11-25)
SEARCH_RESULTS = ("mention found", "no mention found")
CODE_SYSTEMS = ("NACE", "NAF", "ATECO", "WZ", "UK SIC",
                # wave 4, national versions of NACE (decisions.md, 2026-11-27)
                "EMTAK", "TOL", "KAD", "CAE",
                # wave 5 (decisions.md, 2026-11-27)
                "NACE-BEL", "KID", "DB07", "SBI", "SNI",
                # non-EU wave A (decisions.md, 2026-11-29): not built on NACE (sector.NOT_NACE)
                "ISIC", "OKVED", "CNAE-BR", "NAICS")
# From wave 2 batch 1 (decisions.md, 2026-11-26): sites that copy register data, not registers.
AGGREGATORS = ("societe.com", "pappers.fr", "verif.com", "manageo.fr", "kompass.com",
               "dnb.com", "infonet.fr",
               # wave 3, Italy (decisions.md, 2026-11-26)
               "ufficiocamerale.it", "reportaziende.it", "informazione-aziende.it", "atoka.io",
               "companyreports.it", "registroaziende.it", "fatturatoitalia.it",
               # wave 4 (decisions.md, 2026-11-27)
               "inforegister.ee", "teatmik.ee", "finder.fi", "asiakastieto.fi", "kauppalehti.fi",
               "solocheck.ie", "vision-net.ie", "racius.com", "einforma.pt",
               "vrisko.gr", "xo.gr", "icap.gr",
               # wave 5 (decisions.md, 2026-11-27)
               "companyweb.be", "trendstop.be", "bizzy.org", "openthebox.be", "papagal.bg",
               "bulstat.com", "companybook.bg", "proff.dk", "krak.dk", "ownr.dk", "cvrapi.dk",
               "drimble.nl", "oozo.nl", "bedrijvenregister.nl", "companyinfo.nl", "allabolag.se",
               "ratsit.se", "merinfo.se", "proff.se", "hitta.se",
               # non-EU wave A (decisions.md, 2026-11-29)
               "opencorporates.com", "rusprofile.ru", "list-org.com", "checko.ru", "zachestnyibiznes.ru",
               "cnpj.biz", "casadosdados.com.br", "econodata.com.br", "cnpj.info", "zoominfo.com",
               "bizapedia.com", "b2bhint.com", "infobel.com", "africa-companies.com")
MIN_FOSSIL_QUERIES = 4
EARLY_STOP = "stopped after identification"
MAX_VERSION_LEN = 20
# Wave 3 (decisions.md, 2026-11-26): the web search tool has a budget shared by all agents in a
# turn; an agent that ran out says so in its notes and stops searching. Such a record's
# "no mention found" is not a negative (rule 4), so the save flags it.
SEARCH_BUDGET = re.compile(r"(?:web ?search|search(?:es)?|tool)[^.\"]{0,40}"
                           r"(?:budget\b|quota\b|limit\b|exhausted|unavailable)"
                           r"|\b(?:budget|quota)\b[^.\"]{0,30}(?:search|tool|reached|exhausted)",
                           re.I)
# Wave 5 (decisions.md, 2026-11-29): register and legal-form wording in matched_entity that
# contains an energy or commercial word but says nothing about what the body does. Removed
# before the early-stop check, which otherwise asked to search again for every Belgian body
# with an "enterprise number", every trade union and every public-utility foundation.
REGISTER_WORDING = re.compile(r"\b(?:enterprise|company|business|trade register)\s+(?:number|no\.?|id)\b"
                              r"|\btrade[- ]unions?\b|\bpublic[- ]utility\b", re.I)
# A person's name with a title: a flag for a person to look at, never a correction.
PERSON = re.compile(r"\b(?:M\.|Mme|Mlle|Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Prof\.?|Sig\.?|Sig\.ra|Dott\.?)"
                    r"\s+[A-ZÀ-Ý][a-zà-ÿ'-]+(?:\s+[A-ZÀ-Ý][A-Za-zà-ÿ'-]+)?")


def _person_flags(rec: dict) -> list[str]:
    fields = [("status_note", rec.get("status_note")), ("matched_entity", rec.get("matched_entity"))]
    fields += [(f"evidence[{n}].quote", i.get("quote")) for n, i in enumerate(rec.get("evidence") or [])]
    return [f"possible person's name in {name}" for name, text in fields
            if isinstance(text, str) and PERSON.search(text)]


def check_evidence(rec: dict) -> list[str]:
    """Hold an evidence record to the format code relies on, whichever version of the agent's
    instructions produced it. Where `status_reason` starts with one of the fixed reasons and then
    explains, the reason is kept and the explanation moves to `status_note`, word for word.
    Nothing is invented: a reason that matches no fixed phrase is left as it is and flagged, and
    a missing field is flagged, not filled. Returns the flags, also stored in `save_checks`."""
    flags = [f"missing field: {f}" for f in EVIDENCE_FIELDS if f not in rec]
    fs = rec.get("fossil_search")
    if isinstance(fs, dict) and rec.get("status") in ("confident", "uncertain"):
        # A non-business body may stop after identification (wave 4 prompts, [b8]): no fossil
        # queries is then expected, and its fossil outcome is "not searched", never a negative.
        early = str(rec.get("status_note") or "").startswith(EARLY_STOP)
        if early:
            entity = REGISTER_WORDING.sub(" ", str(rec.get("matched_entity") or ""))
            if N.energy_remit(rec.get("name_as_written")) or N.energy_remit(entity):
                flags.append("fossil_search: stopped after identification despite an energy "
                             "or commercial word: search again")
        elif not fs.get("queries"):
            flags.append("fossil_search: no queries recorded")
        elif len(fs["queries"]) < MIN_FOSSIL_QUERIES:
            flags.append(f"fossil_search: fewer than {MIN_FOSSIL_QUERIES} queries")
        if fs.get("result") not in SEARCH_RESULTS:
            flags.append("fossil_search: result not in the fixed list")
    code = (rec.get("activity") or {}).get("code") if isinstance(rec.get("activity"), dict) else None
    if isinstance(code, dict) and code.get("value"):    # from wave 2 (decisions.md, 2026-11-26)
        if code.get("system") not in CODE_SYSTEMS:
            flags.append("activity.code: system not in the fixed list")
        if not code.get("source_url"):
            flags.append("activity.code: no source page")
        elif any(a in code["source_url"] for a in AGGREGATORS):
            flags.append("activity.code: copied from a site that republishes register data")
        if len(str(code.get("version") or "")) > MAX_VERSION_LEN:
            flags.append("activity.code: version is not a short label")
    flags += _person_flags(rec)
    notes = json.dumps({k: v for k, v in rec.items() if k != "evidence"}, ensure_ascii=False)
    if SEARCH_BUDGET.search(notes):
        flags.append("search budget: the agent reports running out of searches")
    status, reason = rec.get("status"), rec.get("status_reason")
    allowed = REASONS.get(status)
    if allowed is None:
        if reason:
            flags.append(f"status_reason given for status {status!r}")
    elif not isinstance(reason, str) or not reason.strip():
        flags.append("status_reason missing")
    else:
        low = reason.strip().lower()
        match = next((a for a in allowed if low.startswith(a)), None)
        if match is None:
            flags.append("status_reason not in the fixed list")
        elif low != match:
            rest = reason.strip()[len(match):].lstrip(" .;:,-\u2013\u2014").strip()
            rec["status_reason"] = match
            if rest:
                note = rec.get("status_note")
                rec["status_note"] = f"{rest} {note}".strip() if note else rest
            flags.append("status_reason split: explanation moved to status_note")
    rec["save_checks"] = flags
    return flags


def check_classified(rec: dict) -> list[str]:
    """An attribute left unknown cites U1, the codebook's rule for unknowns. Where an unknown
    names a hard-case rule (B1 to B19), that rule names a case the label does not give (wave 2
    batch 1: 3 of 10 records); the rule moves to `rule_given`, word for word, and `rule`
    becomes U1. The label and reason are not touched. Returns the flags, stored in `save_checks`."""
    flags = []
    for name, a in (rec.get("attributes") or {}).items():
        if (isinstance(a, dict) and a.get("label") == "unknown"
                and re.fullmatch(r"B\d+", str(a.get("rule") or ""))):
            a["rule_given"], a["rule"] = a["rule"], "U1"
            flags.append(f"{name}: unknown under {a['rule_given']}; rule set to U1")
    rec["save_checks"] = flags
    return flags


KEYS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def tokens(lines: list[str]) -> dict[str, int]:
    """Two measures of usage. `context_at_end`: the last API reply's input (with cache) plus
    output, the figure the harness reports as the agent's tokens and the basis of the estimate
    of about 42,000 per organisation. `processed_incl_cache_reads`: every reply summed, each
    counted once (a reply split into several lines shares one message id); cached text is
    counted again on every turn, so this is much larger."""
    seen: dict[str, int] = {}
    last = 0
    for line in lines:
        m = json.loads(line).get("message")
        if not isinstance(m, dict) or m.get("role") != "assistant" or not m.get("usage"):
            continue
        u = m["usage"]
        last = sum(int(u.get(k) or 0) for k in KEYS)
        seen[m.get("id") or str(len(seen))] = last
    return {"context_at_end": last, "processed_incl_cache_reads": sum(seen.values())}


def save(wave: int, kind: str, case: str, transcript: Path, model: str) -> tuple[Path, dict, dict]:
    lines = transcript.read_text().splitlines()
    rec = parse(record_text(lines))
    if kind == "evidence":
        check_evidence(rec)
    else:
        check_classified(rec)
    inputs = {r["case"]: r for r in json.loads((BASE / f"wave{wave}" / "inputs.json").read_text())}
    if rec.get("org_id") not in (None, case):
        rec.setdefault("save_checks", []).append(f"org_id written as {rec['org_id']!r}, set to case")
    rec["org_id"] = case
    rec["case"] = case
    rec["table_org_id"] = inputs[case]["org_id"] if case in inputs else None
    rec["model"] = model
    rec["run_date"] = dt.date.today().isoformat()
    rec["client"] = "Claude Code"
    used = tokens(lines)
    rec["tokens_used"] = used
    out = BASE / f"wave{wave}" / kind / f"{case}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():  # a rerun: the earlier attempt is kept, never overwritten (2026-11-30)
        old = out.parent / "superseded" / f"{case}.{json.loads(out.read_text()).get('run_date', 'x')}"
        n = len(list(old.parent.glob(f"{old.name}*.json"))) if old.parent.exists() else 0
        old = old.with_name(f"{old.name}.{n + 1}.json")
        old.parent.mkdir(exist_ok=True)
        out.rename(old)
        rec["supersedes"] = str(old.relative_to(BASE))
    out.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    return out, rec, used


def main() -> None:
    wave, kind, case, transcript, model = sys.argv[1:6]
    out, rec, used = save(int(wave), kind, case, Path(transcript), model)
    flags = rec.get("save_checks") or []
    print(f"{out.relative_to(BASE)} status={rec.get('status') or rec.get('label')} "
          f"tokens={used['context_at_end']} (processed {used['processed_incl_cache_reads']})"
          + (f" checks: {'; '.join(flags)}" if flags else ""))


if __name__ == "__main__":
    main()
