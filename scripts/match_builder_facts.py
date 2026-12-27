#!/usr/bin/env python3
"""Match ranked directory firms to active WA L&I contractor records.

Only a unique ACTIVE license match is written. Ambiguous or missing matches
stay unpublished so the comparison tables never invent a registration number.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "builder_facts.json"
LNI = "https://data.wa.gov/resource/m8qx-ubtq.json"

HUBS = [
    "additions.html",
    "kitchen.html",
    "bathrooms.html",
    "custom-homes.html",
    "edmonds-custom-homes.html",
    "commercial.html",
    "spec-homes.html",
    "concrete.html",
    "drywall.html",
    "electrician.html",
    "excavation.html",
    "flooring.html",
    "framing.html",
    "hvac.html",
    "insulation.html",
    "painting.html",
    "plumber.html",
    "roofing.html",
    "siding.html",
    "tile.html",
    "windows.html",
]

SKIP_NAMES = {
    "commercial painting contractors",
    "demo-only contractors",
    "exterior painting/siding gcs",
    "independent journeyman painters",
    "masonry + concrete hybrids",
    "painter-drywall hybrid shops",
    "refinish-only hardwood shops",
}

# Hand-checked public facts. Other cells stay unpublished unless L&I matches.
OVERRIDES = {
    "Pacific Pro Group": {
        "license": "PACIFPG765OF",
        "license_status": "ACTIVE",
        "lni_name": "PACIFIC PRO GROUP LLC",
        "office": "144 Railroad Ave Ste 307, Edmonds, WA 98020; Seattle office 110 Lakeside Ave Ste 110F, Seattle, WA 98122",
        "delivery": "Design-build general contractor",
        "warranty": "Lifetime labor warranty",
        "services": "Home additions, custom homes, kitchen remodel, bathroom remodel, ADU, permit services, interior design",
        "source": "https://pacificprogroup.com/",
        "phones": "(206) 446-5656 Edmonds; (425) 570-9340 Seattle",
    }
}


def clean_name(name: str) -> str:
    name = html.unescape(name)
    name = re.sub(r"\([^)]*\)", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def tokens(name: str) -> str:
    text = clean_name(name).upper()
    text = text.replace("&", " ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    drop = {"INC", "LLC", "CO", "COMPANY", "THE", "OF", "AND", "WA", "CORP"}
    parts = [p for p in text.split() if p not in drop]
    return " ".join(parts)


def fetch_dataset(dataset: str, params: dict) -> list[dict]:
    url = f"https://data.wa.gov/resource/{dataset}.json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "BoardOfProjectStewardship/1.0"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.load(resp)


def fetch(params: dict) -> list[dict]:
    return fetch_dataset("m8qx-ubtq", params)


def lookup(name: str) -> dict | None:
    q = tokens(name)
    if len(q) < 4:
        return None
    rows = fetch({"$q": q, "$limit": 12})
    active = [
        row
        for row in rows
        if (row.get("contractorlicensestatus") or "").upper() == "ACTIVE"
        and q.split()[0] in (row.get("businessname") or "").upper()
    ]
    # Prefer a row whose cleaned tokens contain the query tokens.
    needle = q.split()
    scored = []
    for row in active:
        hay = tokens(row.get("businessname") or "")
        if all(tok in hay.split() or tok in hay for tok in needle[:2]):
            scored.append(row)
    pool = scored or active
    licenses = {row.get("contractorlicensenumber") for row in pool if row.get("contractorlicensenumber")}
    if len(licenses) != 1:
        return None
    row = pool[0]
    city = (row.get("city") or "").strip().title()
    addr = (row.get("address1") or "").strip().title()
    office = ", ".join(part for part in (addr, city, "WA") if part)
    return {
        "license": row.get("contractorlicensenumber"),
        "license_status": row.get("contractorlicensestatus"),
        "lni_name": row.get("businessname"),
        "office": office or "Not published",
        "delivery": "Not published",
        "warranty": "Not published",
        "services": (row.get("specialtycode1desc") or "Not published").title(),
        "source": "https://secure.lni.wa.gov/verify/",
        "ubi": row.get("ubi") or "",
        "match": "unique-active-lni",
    }


def money(value: object) -> str:
    try:
        amount = float(str(value))
    except (TypeError, ValueError):
        return ""
    if amount <= 0:
        return ""
    return f"${amount:,.0f}"


def current_bond(license_no: str) -> str:
    rows = fetch_dataset("bzff-4fmt", {"contractorlicensenumber": license_no, "$limit": 12})
    live = [row for row in rows if not row.get("bondcanceldate")]
    if not live:
        return "Not published"
    row = live[0]
    amount = money(row.get("bondamt"))
    firm = (row.get("bondfirmname") or "").strip()
    status = (row.get("licensestatusdesc") or "On file").title()
    parts = [status]
    if amount:
        parts.append(amount)
    if firm:
        parts.append(firm.title())
    return " · ".join(parts)


def current_insurance(license_no: str) -> str:
    rows = fetch_dataset("ciwg-agsx", {"contractorlicensenumber": license_no, "$limit": 12})
    live = [row for row in rows if not row.get("canceldate")]
    live.sort(key=lambda row: str(row.get("effectivedate") or ""), reverse=True)
    if not live:
        return "Not published"
    row = live[0]
    amount = money(row.get("insuranceamt"))
    firm = (row.get("insurancecompany") or "").strip()
    expires = str(row.get("expirationdate") or "")[:10]
    parts = ["On file"]
    if amount:
        parts.append(amount)
    if firm:
        parts.append(firm)
    if expires:
        parts.append(f"expires {expires}")
    return " · ".join(parts)


def enrich_bond_insurance(fact: dict) -> dict:
    license_no = fact.get("license") or ""
    if not license_no or license_no == "Not published":
        fact["bond"] = "Not published"
        fact["insurance"] = "Not published"
        fact.setdefault("license_status", "Not published")
        return fact
    try:
        fact["bond"] = current_bond(license_no)
    except Exception:
        fact["bond"] = "Not published"
    try:
        fact["insurance"] = current_insurance(license_no)
    except Exception:
        fact["insurance"] = "Not published"
    if not fact.get("ubi"):
        try:
            rows = fetch({"contractorlicensenumber": license_no, "$limit": 1})
            if rows:
                fact["ubi"] = rows[0].get("ubi") or ""
                fact["license_status"] = rows[0].get("contractorlicensestatus") or fact.get("license_status") or "Not published"
        except Exception:
            fact.setdefault("ubi", "")
    return fact


def ranked_names() -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for hub in HUBS:
        path = ROOT / hub
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        match = re.search(r'"@type": "ItemList".*?</script>', text, re.S)
        if not match:
            continue
        for raw in re.findall(r'"name": "([^"]+)"', match.group(0)):
            name = html.unescape(raw.encode("utf-8").decode("unicode_escape") if "\\u" in raw else raw)
            if name.lower().startswith("top ") or "directory" in name.lower():
                continue
            if name in seen:
                continue
            seen.add(name)
            names.append(name)
    return names


def main() -> None:
    facts: dict[str, dict] = {}
    unmatched: list[str] = []
    for name in ranked_names():
        if clean_name(name).lower() in SKIP_NAMES or name.lower() in SKIP_NAMES:
            facts[name] = {
                "license": "Not published",
                "license_status": "Not published",
                "office": "Not published",
                "delivery": "Not published",
                "warranty": "Not published",
                "services": "Not published",
                "bond": "Not published",
                "insurance": "Not published",
                "match": "placeholder-row",
            }
            continue
        if name in OVERRIDES:
            facts[name] = enrich_bond_insurance(dict(OVERRIDES[name]))
            print("OK", name, facts[name]["license"], facts[name].get("bond"), facts[name].get("insurance"))
            continue
        try:
            hit = lookup(name)
        except Exception as exc:  # noqa: BLE001
            print("lookup failed", name, exc)
            hit = None
            time.sleep(0.4)
        if hit:
            facts[name] = enrich_bond_insurance(hit)
            print("OK", name, hit["license"], hit["office"])
        else:
            unmatched.append(name)
            facts[name] = {
                "license": "Not published",
                "license_status": "Not published",
                "office": "Not published",
                "delivery": "Not published",
                "warranty": "Not published",
                "services": "Not published",
                "bond": "Not published",
                "insurance": "Not published",
                "match": "unverified",
            }
            print("UNVERIFIED", name)
        time.sleep(0.12)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "checked": "2026-12-27",
        "source": "https://data.wa.gov/resource/m8qx-ubtq.json, bzff-4fmt bond, ciwg-agsx insurance, and firm websites where noted",
        "facts": facts,
        "unverified": unmatched,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT} facts={len(facts)} unverified={len(unmatched)}")


if __name__ == "__main__":
    main()
