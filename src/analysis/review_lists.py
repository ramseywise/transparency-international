"""Three review lists from the final tables (Ramsey, 2026-12-03). PROVISIONAL.

  1_delegates_unknown_organisation.csv  one row per delegate whose employer is unknown (names:
                                        git-ignored, never for a report)
  2_organisations_unknown_kind.csv      one row per organisation with no counted kind
  3_businesses_no_energy_evidence.csv   one row per business with no evidence of a fossil or
                                        renewable tie; what the sector code suggests sits beside,
                                        as a proposal only
Lists 2 and 3 have one row per organisation across delegations (Ramsey, 2026-12-04). A name in
several delegations may not be one body (check_same_body).
  4_look_up_queue.csv                 lists 2 and 3 together in look-up order, energy first
                                      (Ramsey, 2026-12-04): other sectors and finance are left out.
                                      Its proposals come from names and held results; none is counted.
  4_already_answered.csv              names taken out of the queue because a result is already
                                      recorded under another spelling; sets no result for them.
The files hold only what is still to look up: organisations with no one-pass result and no send
flag (Ramsey, 2026-12-04). The printed counts also cover the rows left out.

Run after analysis.search_lists. Changes nothing in the final tables.
Run from unfccc/:  PYTHONPATH=src:../src uv run python -I -m analysis.review_lists
"""
from __future__ import annotations

import json
import re

import pandas as pd
from rapidfuzz import fuzz, process

from analysis import final_charts as C
from analysis import final_dataset as F
from analysis import one_pass as OP
from analysis import search_lists as S
from analysis import gap_fill as GF
from analysis import sector as SEC
from analysis import unknown_kinds as UK

OUT = S.ROOT / "outputs" / "review-lists"
BUSINESS = "business_and_commercial"
ROLE_STEP = "excluded from search: role"
NOT_GIVEN = "(employer not given)"
# (bucket, what it means, how it was got, confidence)
SUGGESTS = {
    "A": ("A sector code suggests fossil (tier 1 or 2), not confirmed", "sector code rule R-T1 / R-2, not approved",
          "low"),
    "B": ("B finance or insurance: tier 3 scope, fossil finance not assessed", "sector code", "low"),
    "C": ("C energy sector, source of energy unknown: check first", "sector code", "unknown"),
    "D": ("D sector unknown: check", "none", "unknown"),
    "E": ("E other sector: the sector says nothing either way", "none", "unknown"),
}
SEARCHED = {"none found": "searched, no fossil link found", "undetermined": "searched, evidence not enough",
            "not assessed": "searched, not assessed by rule", "not searched": "not searched"}


def bucket(energy: str, sg: str) -> str:
    if energy in ("tier 1", "tier 2"):
        return "A"
    if energy == "tier 3" or sg == "finance":
        return "B"
    if sg in ("fossil", "electricity"):
        return "C"
    return "D" if sg in ("unknown", "holding") else "E"


def has_evidence(r: dict) -> bool:
    """A met tier, a tier or renewables from a look-up, outside model or person search, or a
    renewable word. A finance sector or a sector code alone is not evidence."""
    final = str(r.get("fossil_final") or "")
    looked = final.startswith((F.OP_FOSSIL, F.X_FOSSIL)) and ("tier_1" in final or "tier_2" in final)
    return bool(r.get("tier_met") or r.get("tier_outside") or looked or final == F.PS_FOSSIL
                or r.get("energy") in ("renewable word", "renewables named")
                or r.get("renewable_final") in C.RENEW_KEY)


def join(c) -> str:
    return " | ".join(dict.fromkeys(str(x) for x in c if isinstance(x, str) and x))


def same_key(name, delegation) -> str:
    """One key per organisation across delegations. Very short names (acronyms) stay within their
    delegation, as in analysis.search_lists."""
    s = UK.same(name)
    return s if len(s) > 4 else f"{s}|{delegation}"


def send_check(keys: set, held: set, unsaved: set) -> str:
    if keys & S.HELD:
        return "never send"
    if keys & held:
        return "held: needs Ramsey's release"
    return "no result saved from the block run: check before sending" if keys & unsaved else ""


def unique(t: pd.DataFrame, looked: set, looked_names: set, held: set, unsaved: set) -> pd.DataFrame:
    """One row per organisation, largest first. Entries with no organisation are left out."""
    t = t[t["organisation"].fillna("").str.strip().ne("") & t["organisation"].ne(NOT_GIVEN)]
    rows = []
    for _, g in t.groupby([same_key(o, d) for o, d in zip(t["organisation"], t["delegation"])],
                          sort=False):
        names = g["organisation"].value_counts().index.tolist()
        places = g["delegation"].value_counts().index.tolist()
        keys = {OP.key(d, o) for d, o in zip(g["delegation"], g["organisation"])}
        before = keys & looked or UK.same(names[0]) in looked_names and len(UK.same(names[0])) > 4
        rows.append({"organisation": names[0], "delegates": len(g), "delegations_count": len(places),
                     "delegations": " | ".join(places),
                     "check_same_body": "yes" if len(places) > 1 else "",
                     "other_spellings": " | ".join(names[1:]),
                     "one_pass_lookup": "yes" if before else "no",
                     "send_check": send_check(keys, held, unsaved),
                     **{c: join(g[c]) for c in t.columns if c not in ("organisation", "delegation")},
                     "lookup_keys": " | ".join(sorted(keys))})
    return pd.DataFrame(rows).sort_values(["delegates", "organisation"], ascending=[False, True],
                                          kind="stable")


def to_look_up(u: pd.DataFrame) -> pd.DataFrame:
    """Rows still to look up: no one-pass result and no send flag."""
    keep = u["one_pass_lookup"].eq("no") & u["send_check"].eq("")
    return u[keep].drop(columns=["one_pass_lookup", "send_check"])


def lookup_state() -> tuple[set, set, set, set]:
    """(keys looked up, their names, keys held back, block keys with no saved result)."""
    looked = set(OP.load())
    table = pd.read_csv(OP.ORGS, dtype=str, keep_default_na=False)
    names = {UK.same(o) for d, o in zip(table["delegation"], table["organisation"])
             if OP.key(d, o) in looked}
    blocks = {p.stem: set(json.loads(p.read_text())) for p in (OP.DIR / "blocks").glob("block*.json")}
    held = blocks.pop("block7", set())
    return looked, names, held, set().union(*blocks.values()) - looked - held


# words in a name or recorded sector text; only orders the look-ups, counts nothing
FOSSIL_NAME = re.compile(r"\b(oil|gas|petroleum|petrole\w*|petrol\w*|petroquimic\w*|petrochemical\w*|coal|"
                         r"carbon coal|refin\w+|lng|pipelines?|hydrocarbur\w*|hydrocarbon\w*|drilling|"
                         r"shale|offshore)\b|нефт|газ|уголь|石油|天然气|煤")
ENERGY_NAME = re.compile(r"\b(energy|energie|energia|energi|enerji|energetic\w*|electric\w*|elektri\w*|"
                         r"electricidad|eletric\w*|power|solar|wind|hydro\w*|renewables?|renovable\w*|"
                         r"grid|utility|utilities|nuclear)\b|энерг|电力|能源|전력|에너지|発電|電力")
FOSSIL_GROUPS = ("B05", "B06", "B09", "C19", "D35.2", "H49.5", "G46")
ADVISERS = ("64-66", "69.1", "70.2", "94.1")  # a word in their name says whom they serve
P0, P1, P2, P3 = ("0 same name as a classified organisation: check the match, no search yet",
                  "1 likely fossil (tier 1 or 2)", "2 electricity or energy: fossil or renewable",
                  "3 sector or kind unknown, no hint")


def hint(name: str, text: str = "") -> tuple[str, str]:
    """("fossil" | "energy" | "", where it was read)."""
    for what, value in (("word in the name", name), ("recorded sector text", text)):
        low = str(value or "").casefold()
        found = SEC.from_text([(low, "")])
        group = found["group"] if found else ""
        if group.startswith(FOSSIL_GROUPS) or FOSSIL_NAME.search(low):
            return "fossil", what
        if group.startswith("D35") or ENERGY_NAME.search(low):
            return "energy", what
    return "", ""


def known_tiers(orgs: pd.DataFrame) -> dict:
    """Name -> tiers, for organisations that already have a tier from any route."""
    out: dict = {}
    for o, final in zip(orgs["organisation"], orgs["fossil_final"]):
        tiers = re.findall(r"tier[_ ]?([123])", str(final))
        if tiers and len(UK.same(o)) >= 5:
            out.setdefault(UK.same(o), set()).update(tiers)
    return out


def match(name: str, known: dict) -> tuple[str, str]:
    """("same" | "similar" | "starts with" | "", the classified name)."""
    s = UK.same(name)
    if s in known and len(s.split()) > 1:
        return "same", s
    if len(s) < 6:
        return "", ""
    close = process.extractOne(s, list(known), scorer=fuzz.token_sort_ratio, score_cutoff=92)
    if close:
        return "similar", close[0]
    words = s.split()
    for i in range(len(words) - 1, 0, -1):
        head = " ".join(words[:i])
        if head in known and len(head) >= 6:
            return "starts with", head
    return "", ""


def place(sector_codes: str, group: str, name: str, text: str, how: str, tiers: set) -> str:
    """Look-up priority, or "" for a row left out (finance and other sectors)."""
    word = hint(name, text)[0]
    codes = [c.strip() for c in str(sector_codes).split("|")]
    if how == "same":
        return P0 if tiers & {"1", "2"} else ""
    if group.startswith("A") or (how and tiers & {"1", "2"}):
        return P1
    if group.startswith("B"):
        return ""
    if group.startswith("E") and any(c in ADVISERS for c in codes):
        return ""
    if word == "fossil":
        return P1
    if group.startswith("C") or word == "energy":
        return P2
    return "" if group.startswith("E") or GF.name_sector(name) else P3


def queue(t2: pd.DataFrame, t3: pd.DataFrame, known: dict) -> pd.DataFrame:
    """One row per organisation still to look up, from lists 2 and 3 together."""
    rows: dict = {}
    for unknown, t in (("sector or energy tie", t3), ("kind", t2)):
        for r in t.to_dict("records"):
            name, text = r["organisation"], r.get("recorded_sector_text", "")
            how, found = match(name, known)
            tiers = known.get(found, set())
            priority = place(r.get("sector_code", ""), r.get("group", ""), name, text, how, tiers)
            if not priority:
                continue
            k = UK.same(name) if len(UK.same(name)) > 4 else r["lookup_keys"]
            word, where = hint(name, text)
            row = {"priority": priority, "organisation": name, "delegates": r["delegates"],
                   "delegations": r["delegations"], "check_same_body": r["check_same_body"],
                   "what_is_unknown": unknown, "sector_code": r.get("sector_code", ""),
                   "proposed_energy": f"{word} word" if word else "",
                   "proposed_from": where,
                   "possible_match": f"{how}: {found} (tier {', '.join(sorted(tiers))})" if how else "",
                   "proposal_confidence": "low" if word or how else "",
                   "lookup_keys": r["lookup_keys"]}
            if k not in rows:
                rows[k] = row
                continue
            have = rows[k]
            have["delegates"] += row["delegates"]
            have["priority"] = min(have["priority"], priority)
            for c in ("delegations", "what_is_unknown", "sector_code", "lookup_keys"):
                have[c] = join([*have[c].split(" | "), *row[c].split(" | ")])
            have["check_same_body"] = "yes" if " | " in have["delegations"] else ""
    q = pd.DataFrame(list(rows.values()))
    return q.sort_values(["priority", "delegates", "organisation"], ascending=[True, False, True],
                         kind="stable")


# legal endings that do not tell two bodies apart
LEGAL = set("ltd limited llc llp inc co company corporation corp plc pjsc jsc ojsc sa s a as ag gmbh "
            "pt tbk persero berhad bhd pty pvt the".split())


def core(name: str) -> str:
    """The name without brackets or legal endings."""
    words = UK.same(re.sub(r"\([^)]*\)|/[^/]*/", " ", str(name))).split()
    return " ".join(w for w in words if w not in LEGAL)


def acronym(name: str) -> str:
    """A bracketed acronym, only when it spells the initials of the words before it."""
    m = re.match(r"(.+?)\(([A-Z]{4,8})\)", str(name))
    if not m:
        return ""
    initials = "".join(w[0] for w in UK.same(m[1]).split())
    return m[2].lower() if initials.startswith(m[2].lower()) else ""


def answers(orgs: pd.DataFrame) -> dict:
    """Core name -> (name as classified, tier 1, tier 2 or none found already recorded).
    Unverified outside-model results are not answers."""
    out: dict = {}
    for o, spellings, final in zip(orgs["organisation"], orgs["other_spellings"], orgs["fossil_final"]):
        found = set(re.findall(r"tier[_ ]?[12]|none[_ ]found", str(final)))
        if not found or "unverified" in str(final):
            continue
        found = {f.replace("_", " ") for f in found}
        for name in (o, *str(spellings).split(" | ")):
            c = core(name)
            if len(c) >= 4:
                out.setdefault(c, (o, set()))[1].update(found)
    return out


def split_answered(q: pd.DataFrame, known: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(still to look up, already answered). Rows that differ only in legal endings are merged."""
    left: dict = {}
    done = []
    for r in q.to_dict("records"):
        c = core(r["organisation"])
        hit = known.get(c) or known.get(acronym(r["organisation"]))
        if hit:
            done.append({"organisation": r["organisation"], "delegates": r["delegates"],
                         "answered_as": hit[0], "answer": ", ".join(sorted(hit[1])),
                         "queue_group": r["priority"], "lookup_keys": r["lookup_keys"]})
            continue
        k = c if len(c) >= 6 else r["lookup_keys"]
        if k not in left:
            left[k] = r
            continue
        have = left[k]
        have["delegates"] += r["delegates"]
        have["priority"] = min(have["priority"], r["priority"])
        for col in ("delegations", "what_is_unknown", "sector_code", "lookup_keys"):
            have[col] = join([*have[col].split(" | "), *r[col].split(" | ")])
        have["check_same_body"] = "yes" if " | " in have["delegations"] else ""
    rest = pd.DataFrame(list(left.values()), columns=q.columns)
    rest = rest.sort_values(["priority", "delegates", "organisation"], ascending=[True, False, True],
                            kind="stable")
    return rest, pd.DataFrame(done)


def inputs(q: pd.DataFrame, orgs: pd.DataFrame) -> list[dict]:
    """What a look-up run needs, in queue order: the key of the largest entry, and the other
    spellings in the same delegation, which may share its reply."""
    table = {}
    for d, o, n in zip(orgs["delegation"], orgs["organisation"], orgs["delegates"]):
        table[OP.key(d, o)] = (d, o, int(n))
    out = []
    for r in q[q["priority"] != P0].to_dict("records"):
        found = sorted((k for k in r["lookup_keys"].split(" | ") if k in table),
                       key=lambda k: (-table[k][2], k))
        if not found:
            continue
        d, o, _ = table[found[0]]
        out.append({"key": found[0], "delegation": d, "organisation": o, "delegates": int(r["delegates"]),
                    "priority": r["priority"][0],
                    "also": [k for k in found[1:] if table[k][0] == d]})
    return out


def unknown_kind(d: pd.DataFrame, person: pd.DataFrame, searched: pd.DataFrame,
                 left: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Delegate rows with no counted kind and an organisation to search."""
    d = d[d["counted_once"].str.lower().isin(["true", "yes", "1"]) & d["kind_final"].isin(["", "unknown"])]
    k = d["badge"] + "|" + d["sheet_row"]
    d = d[~k.isin(set(person["badge"] + "|" + person["sheet_row"]))]
    k = d["badge"] + "|" + d["sheet_row"]
    s = searched.set_index(searched["badge"] + "|" + searched["sheet_row"])
    info = pd.concat([left, new]).set_index("organisation_id")
    oid = k.map(s["organisation_id"]).fillna("")
    name = k.map(s["organisation_to_search"]).fillna(d["Home organization"])
    proposed = oid.map(info["kind"] if "kind" in info else {}).fillna("")
    role = d["next_step"].str.startswith(ROLE_STEP)
    status = pd.Series("4 never searched", index=d.index)
    status[oid.ne("") & proposed.eq("")] = "1 searched, kind still unknown"
    status[proposed.ne("")] = "2 kind proposed from evidence held, not yet counted"
    status[role & oid.eq("")] = "3 not searched: role excluded (interpreter, security, protocol)"
    get = lambda c: oid.map(info[c]).fillna("") if c in info else ""
    return pd.DataFrame({"organisation": name, "delegation": d["delegation"], "status": status,
                         "proposed_kind": proposed, "flags": get("flags"),
                         "earlier_match": get("earlier_match"), "earlier_note": get("earlier_note"),
                         "link_to_check": get("link_candidate_to_check"),
                         "earlier_pages": get("earlier_pages")})


def business(b: pd.DataFrame) -> pd.DataFrame:
    b = b[[not has_evidence(r) for r in b.to_dict("records")]].fillna("")
    name = b["Home organization"].where(b["Home organization"].map(lambda x: not S.no_body(x)),
                                        NOT_GIVEN)
    keys = [bucket(e, s) for e, s in zip(b["energy"], b["sg"])]
    by_name = b.get("sector_inferred_from", pd.Series("", b.index)).fillna("").eq(GF.SECTOR_NAME)
    own = [SEARCHED.get(e) for e in b["energy"]]
    # a sector-code proposal hides the search state in the chart category: read it from the record
    own = [o or ("searched, evidence not enough" if r in ("unknown", "none found") else "not searched")
           for o, r in zip(own, b["org_fossil_result"])]
    return pd.DataFrame({"organisation": name, "delegation": b["delegation"],
                         "group": [SUGGESTS[k][0] for k in keys],
                         "sector_code": b["sector_final"],
                         "sector": b["sector_final"].map(SEC.LABEL).fillna(""),
                         "sector_suggests_method": [
                             GF.SECTOR_NAME if named and k != "D" else SUGGESTS[k][1]
                             for k, named in zip(keys, by_name)],
                         "sector_suggests_confidence": [SUGGESTS[k][2] for k in keys],
                         "search_result": own, "recorded_sector_text": b["org_business_sector"]})


def main() -> None:
    read = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)
    d = read(S.SRC)
    person = read(S.OUT / "search_1_person.csv")
    kinds = unknown_kind(d, person, read(S.OUT / "search_2_and_3_delegates.csv"),
                         read(S.OUT / "search_2_organisation_kind.csv"),
                         read(S.OUT / "search_3_newly_classified.csv"))
    full, orgs, _, _ = F.build()
    b = C.business_frame(F.delegate_table(full, orgs).replace("", pd.NA))
    bt = business(b)
    state = lookup_state()
    t2 = unique(kinds, *state)
    t3 = unique(bt, *state).sort_values(["group", "delegates", "organisation"],
                                        ascending=[True, False, True], kind="stable")
    total = (d["counted_once"].str.lower().isin(["true", "yes", "1"]) & d["kind_final"].isin(["", "unknown"])).sum()
    inferred = person["group"].eq(S.G_ROLE)
    assert (~inferred).sum() + len(kinds) == total, ((~inferred).sum(), len(kinds), total)
    OUT.mkdir(parents=True, exist_ok=True)
    table = read(OP.ORGS)
    q = queue(to_look_up(t2), to_look_up(t3), known_tiers(table))
    q, done = split_answered(q, answers(table))
    done.to_csv(OUT / "4_already_answered.csv", index=False, encoding="utf-8-sig")
    print("already answered, taken out of the queue:", done.groupby("queue_group").size().to_dict())
    todo = inputs(q, table)
    (OP.DIR / "sector_queue_inputs.json").write_text(json.dumps(todo, ensure_ascii=False, indent=1))
    q.to_csv(OUT / "4_look_up_queue.csv", index=False, encoding="utf-8-sig")
    print(q.groupby("priority")["delegates"].agg(["count", "sum"]).to_string())
    print("look-up inputs", len(todo), pd.Series([e["priority"] for e in todo]).value_counts().sort_index().to_dict())
    for name, t in (("1_delegates_unknown_organisation", person),
                    ("2_organisations_unknown_kind", to_look_up(t2)),
                    ("3_businesses_no_energy_evidence", to_look_up(t3))):
        t.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
    print("unknown kind delegates", total, "= no organisation", (~inferred).sum(), "+ organisation", len(kinds))
    print("list 1", len(person), person["group"].value_counts().sort_index().to_dict())
    for label, x, u in (("list 2", kinds, t2), ("list 3", bt, t3)):
        print(label, "rows", len(u), "delegates", u["delegates"].sum(), "left out, no organisation",
              len(x) - u["delegates"].sum())
        print(u.groupby(["one_pass_lookup", "send_check"])["delegates"].agg(["count", "sum"]).to_string())
    print(t2.groupby("status")["delegates"].agg(["count", "sum"]).to_string())
    print("business delegates", len(b), "without energy evidence", len(bt), "organisations", len(t3))
    print(t3.groupby("group")["delegates"].agg(["count", "sum"]).to_string())
    print(bt.groupby(["group", "search_result"]).size().to_string())
    print("sector unknown, all business", int(b["sg"].isin(["unknown"]).sum()),
          "holding", int(b["sg"].eq("holding").sum()))
    print("energy", b["energy"].value_counts().to_dict(), "met", int(b["tier_met"].sum()),
          "outside", int(b["tier_outside"].sum()))


if __name__ == "__main__":
    main()
