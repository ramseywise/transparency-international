"""Apply a first, source-backed pass over high-volume commercial organisations
that had no sector or energy signal.

This deliberately records positive evidence only.  It does not turn absence of a
fossil or renewable reference into a negative finding.  Run from ``unfccc/``:

    PYTHONPATH=src UV_CACHE_DIR=/tmp/unfccc-uv-cache uv run python -I \
        -m cleaning.apply_unknown_commercial_research
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

CSV = Path("data/processed/delegates_with_references.csv")
FIELDS = ("research_kind", "research_sector", "research_fossil_link",
          "research_renewable_link", "research_confidence", "research_evidence_ref",
          "research_notes")


def key(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", value)


# (delegation, exact recorded-name variants, sector, fossil finding, renewable finding, URL)
# URLs are first-party reports/pages.  “not assessed” is intentionally not a negative label.
FINDINGS = (
    ("Azerbaijan", ("SOCAR",), "oil and gas: integrated upstream, midstream and downstream",
     "yes — extraction, refining, transport and sale of oil and gas", "not assessed",
     "https://www.socar.az/mediafiles/reports/maliyye-hesabatlari/en/A1_IFRS_Consolidated_report_2023_ENG.pdf#page=14"),
    ("Indonesia", ("PT Pertamina (Persero)", "Pertamina"),
     "integrated oil, gas, refining, petrochemicals and energy", "yes — oil and gas production and refining", "yes — power and new/renewable-energy subholding",
     "https://www.pge.pertamina.com/Media/Uploads/investor/9M2023%20Investor%20Presentation%20%28Performances%20and%20Sustainability%29.pdf#page=5"),
    ("Russian Federation", ("Gazprom PJSC",), "natural gas production, transport and supply",
     "yes — natural gas production, transport and supply", "not assessed",
     "https://www.gazprom.com/about/"),
    ("China", ("State Grid Corporation of China",), "electricity transmission, distribution and generation",
     "yes — fossil-fuel electricity generation in the group portfolio", "yes — renewable electricity integration",
     "https://www.sgcc.com.cn/html/sgcc_main_en/col2017112404/column_2017112404_1.html"),
    ("China", ("China Petrochemical Corporation (Sinopec Group)",),
     "oil and gas refining, petrochemicals and fuel marketing", "yes — petroleum refining and fuel marketing", "not assessed",
     "https://www.sinopecgroup.com/group/en/about_sinopec/"),
    ("China", ("CNPC",), "integrated oil and gas exploration, production, refining and sales",
     "yes — oil and gas exploration, production and refining", "yes — new-energy business named",
     "https://www.cnpc.com.cn/en/csr2024enhmshn/202507/2e8051e5aaf34f88a36eefb5cbfbfd41/files/192d84613a4e43d690adf6d14d2dcf5d.pdf#page=1"),
    ("United Arab Emirates", ("Masdar",), "renewable energy and green hydrogen",
     "not assessed", "yes — renewable-energy company and green-hydrogen developer",
     "https://masdar.ae/en/our-company/about-masdar"),
    ("Oman", ("PT PLN Indonesia Power Renewables",), "renewable electricity generation and development",
     "not assessed", "yes — renewable-power business", "https://www.plnindonesiapower.co.id/"),
    ("Morocco", ("Moroccan Agency for Solar Energy",), "solar energy and green hydrogen development",
     "not assessed", "yes — solar-energy development", "https://www.masengy.ma/en"),
    ("China", ("LONGi",), "solar photovoltaic manufacturing", "not assessed",
     "yes — solar photovoltaic products and solutions", "https://www.longi.com/en/about-us/"),
    ("Republic of Korea", ("Korea District Heating Corporation",),
     "district heating and electricity generation", "yes — heat and power generation uses fossil fuels", "yes — renewable and waste-heat energy projects",
     "https://www.kdhc.co.kr/eng/contents.do?key=253"),
    ("Finland", ("Neste Corporation",), "oil refining and renewable fuels", "yes — oil refining and petroleum products",
     "yes — renewable fuels", "https://www.neste.com/company/who-we-are"),
    ("Türkiye", ("BBVA",), "banking and financial services", "not assessed", "not assessed",
     "https://www.bbva.com/en/about-us/"),
    ("Türkiye", ("Ziraat  Bank",), "banking and financial services", "not assessed", "not assessed",
     "https://www.ziraatbank.com.tr/en/our-bank/about-us"),
    ("United Republic of Tanzania", ("CRDB Bank", "CRDB Bank PLC"), "banking and financial services",
     "not assessed", "not assessed", "https://crdbbank.co.tz/en/about-us"),
    ("Türkiye", ("Turkish Airlines",), "passenger and cargo air transport", "not assessed", "not assessed",
     "https://investor.turkishairlines.com/en/corporate-governance/company-profile"),
)


def main() -> None:
    df = pd.read_csv(CSV, dtype=str, keep_default_na=False, low_memory=False)
    for column in FIELDS:
        if column not in df:
            df[column] = ""
    changed = 0
    for delegation, names, sector, fossil, renewable, url in FINDINGS:
        wanted = {key(name) for name in names}
        hit = (df["Nominated by"].eq(delegation)
               & df["Home organization"].map(key).isin(wanted))
        # Do not replace prior researcher-supplied decisions.
        hit &= df["research_evidence_ref"].eq("")
        n = int(hit.sum())
        if not n:
            raise ValueError(f"No unannotated rows for {delegation}: {names}")
        df.loc[hit, list(FIELDS)] = [
            "commercial", sector, fossil, renewable, "medium (first-party source; not expert-checked)",
            url, "High-volume unknown-commercial pass, 2026-12-03. Positive evidence only; no negative energy conclusion.",
        ]
        changed += n
        print(f"{delegation}: {names[0]} — {n} rows")
    df.to_csv(CSV, index=False)
    print(f"Updated {changed} rows in {CSV}")


if __name__ == "__main__":
    main()
