"""Turn the saved Cup of Excellence result pages into one tidy table of lots.

Every page has the same idea but a different layout (column order, names, kg or lb,
comma or dot decimals), so columns are matched by meaning, not position.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

KG_TO_LB = 2.2046226
COLS = [  # (tidy name, header pattern) - first match wins
    ("lot", r"^(rank|ranking|lot)$"),
    ("score", r"^score$"),
    ("buyer_location", r"(buyer.?s? location|bidder.?s? location|origin of buyer|^origin$)"),
    ("buyer", r"(company name|winner|buyer|business name|high bidder)"),
    ("total", r"total"),
    ("price", r"(bid|price|\$/lb)"),
    ("weight", r"(weight|weigth|wight|pounds)"),
    ("farmer", r"farmer"),
    ("farm", r"^(farm|lot)"),
    ("process", r"^(process|proceso)"),
    ("variety", r"^(variety|varietal|variedad)"),
    ("region", r"^region"),
]


def clean(cell):
    cell = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", cell)          # links -> text
    cell = cell.replace("\\", "").replace("**", "").replace("<br>", " ")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", cell)).strip()


def number(text):
    """'$ 17,281.98' -> 17281.98, '90,80' -> 90.8, '$7400.27' -> 7400.27"""
    s = re.sub(r"[^\d.,]", "", text or "").strip(".,")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    elif s.count(".") > 1:
        head, tail = s.rsplit(".", 1)
        s = head.replace(".", "") + "." + tail
    return float(s)


def tables(md):
    """Yield (section title, header, rows) for each table on a page."""
    parts = re.split(r"^#### \[(.*?)\]\(.*\)$", md, flags=re.M)
    for title, body in zip(parts[1::2], parts[2::2]):
        rows = [[clean(c) for c in line.strip().strip("|").split("|")]
                for line in body.split("\n") if line.startswith("|")]
        rows = [r for r in rows if any(c and not re.fullmatch(r"[-: ]+", c) for c in r)]
        if len(rows) > 1:
            yield title, rows


def header_map(header):
    used, out = set(), {}
    for i, h in enumerate(header):
        for name, pattern in COLS:
            if name not in used and re.search(pattern, h.lower().strip()):
                out[name] = i
                used.add(name)
                break
    return out


def parse_page(path):
    country, year = re.match(r"(.+)-(\d{4})$", path.stem).groups()
    country = country.replace("-", " ").title()
    md = path.read_text()
    lots, info = [], []
    for title, rows in tables(md):
        is_auction = "Auction" in title
        if not (is_auction or re.search(r"(COE|NW) (Competition )?Results", title)):
            continue
        kind = "National Winner" if title.startswith("NW") else "Cup of Excellence"
        cols = header_map(rows[0])
        get = lambda r, k: r[cols[k]] if k in cols and cols[k] < len(r) else ""
        in_kg = "weight" in cols and "kg" in rows[0][cols["weight"]].lower()
        for n, r in enumerate(rows[1:], 1):
            if r == rows[0] or re.search(r"^(total|average|avg)", " ".join(r).strip().lower()):
                continue
            row = dict(country=country, year=int(year), auction=kind, row_no=n,
                       lot=get(r, "lot").upper() or None, score=number(get(r, "score")),
                       farm=get(r, "farm") or None)
            if is_auction:
                w = number(get(r, "weight"))
                row.update(weight_lb=w * KG_TO_LB if (w and in_kg) else w, price_usd_lb=number(get(r, "price")),
                           total_usd=number(get(r, "total")), buyer_raw=get(r, "buyer") or None,
                           buyer_location=get(r, "buyer_location") or None)
                lots.append(row)
            else:
                row.update({k: get(r, k) or None for k in ("farmer", "process", "variety", "region")})
                info.append(row)
    return lots, info


def parse_all(folder):
    lots, info = [], []
    for p in sorted(Path(folder).glob("*.md")):
        a, b = parse_page(p)
        lots += a
        info += b
    return pd.DataFrame(lots), pd.DataFrame(info)


if __name__ == "__main__":
    a, b = parse_all("data/raw/auctions")
    print(len(a), len(b))
