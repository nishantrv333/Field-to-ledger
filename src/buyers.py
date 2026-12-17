"""Buyer names: split group purchases into members, then merge spelling variants.

The result pages type each buyer by hand, so one company can appear many ways
("Wataru & Co., Ltd.", "Wataru & Co., Ltd. – Japan", "Wataru for Voila Coffee").
"""
import re
import unicodedata

COUNTRIES = {
    "japan": "Japan", "south korea": "South Korea", "korea": "South Korea", "taiwan": "Taiwan", "china": "China",
    "saudi arabia": "Saudi Arabia", "ksa": "Saudi Arabia", "indonesia": "Indonesia", "thailand": "Thailand",
    "australia": "Australia", "norway": "Norway", "germany": "Germany", "italy": "Italy", "france": "France",
    "denmark": "Denmark", "brazil": "Brazil", "mexico": "Mexico", "usa": "United States", "us": "United States",
    "united states": "United States", "uk": "United Kingdom", "united kingdom": "United Kingdom", "england": "United Kingdom",
    "uae": "United Arab Emirates", "united arab emirates": "United Arab Emirates", "canada": "Canada", "hk": "Hong Kong",
    "hong kong": "Hong Kong", "singapore": "Singapore", "malaysia": "Malaysia", "switzerland": "Switzerland",
    "netherlands": "Netherlands", "the netherlands": "Netherlands", "bulgaria": "Bulgaria", "greece": "Greece",
    "sweden": "Sweden", "poland": "Poland", "kuwait": "Kuwait", "qatar": "Qatar", "peru": "Peru", "colombia": "Colombia",
    "guatemala": "Guatemala", "el salvador": "El Salvador", "honduras": "Honduras", "costa rica": "Costa Rica",
    "nicaragua": "Nicaragua", "ecuador": "Ecuador", "ethiopia": "Ethiopia", "lithuania": "Lithuania", "nyc": "United States",
    "spain": "Spain", "belgium": "Belgium", "austria": "Austria", "ireland": "Ireland", "philippines": "Philippines",
    "vietnam": "Vietnam", "new zealand": "New Zealand", "romania": "Romania", "russia": "Russia", "jordan": "Jordan",
    "czech republic": "Czech Republic", "finland": "Finland", "estonia": "Estonia", "turkey": "Turkey", "bahrain": "Bahrain", "oman": "Oman",
}
SUFFIX = r"(Co\.?,? ?Ltd\.?|CO\.?,? ?LTD\.?|Ltd\.?|LTD\.?|Inc\.?|INC\.?|LLC|Llc|L\.L\.C\.?|S\.? ?A\.? de C\.? ?V\.?|S\.A\.?|S\.R\.L\.?|Limited|LIMITED|Corp\.?|GmbH|LTD\(.*?\))"


def split_members(raw):
    """'A Roastworks, Songdo Coffee, X Co., Ltd.' -> ['A Roastworks', 'Songdo Coffee', 'X Co. Ltd.']"""
    s = unicodedata.normalize("NFKC", raw or "").replace("’", "'")
    s = re.sub(r"\(([^)]*)\)", lambda m: "(" + m.group(1).replace(",", " ") + ")", s)
    s = re.sub(r"(?i)\bco\.?\s*,\s*(ltd|limited)", r"Co \1", s)
    s = re.sub(r",\s*" + SUFFIX, r" \1", s)
    parts = re.split(r"\s*[,;]\s*|\s*//\s*|\s+/\s*|/\s+"
                     r"|(?<!Co)(?<!CO)(?<!Ltd)(?<!LTD)(?<!PT)(?<!Inc)(?<!INC)(?<!S\.A)(?<!\bS)\.\s+(?=[A-Z])", s)
    return [p.strip(" .;") for p in parts if re.search(r"\w", p)]


def split_location(name):
    """'Nozy Coffee – Japan' -> ('Nozy Coffee', 'Japan')"""
    loc = None
    for pattern in (r"\s+[–-]\s*([A-Za-z .]+)$", r"\s*\(([A-Za-z .]+)\)\s*$"):
        m = re.search(pattern, name)
        if m and m.group(1).lower().strip(" .") in COUNTRIES:
            loc, name = COUNTRIES[m.group(1).lower().strip(" .")], name[: m.start()].strip()
    return name, loc


def key(name):
    s = name.lower().replace("&", " and ").replace("+", " and ").replace("'", "")
    s = re.sub(r"\b(co\.? ?,? ?ltd|coltd|ltd|limited|inc|llc|corp|corporation|gmbh|s\.?a\.? de c\.?v|s\.?a\.?s?|pt|cv|as)\b\.?", " ", s)
    s = re.sub(r"\b(the|coffees?|coffe|cafe|caffe|roasters?|roastery|roasting|rosters|specialty|company|co|trading|international)\b", " ", s)
    s = re.sub(r"[^\w\u3040-\u9fff\uac00-\ud7af]+", "", s)
    if len(s) < 3:                      # 'L Coffee Roasters' -> keep the whole name
        s = re.sub(r"\W+", "", name.lower().replace("roasters", "roaster"))
    return s


# (pattern on the lower-case name, canonical name, home country if published on a result page or in the legal name)
ALIASES = [
    (r"^wataru", "Wataru & Co.", "Japan"), (r"marukai", "Marukai (for partner roasters)", "Japan"),
    (r"kaldi|camel coffee", "Camel Coffee (Kaldi)", "Japan"), (r"brew ?92", "Brew92", "Saudi Arabia"),
    (r"sulalat", "Sulalat", "Saudi Arabia"), (r"m\.? ?i\.? ?coffee", "M.I. Coffee", "South Korea"),
    (r"fadie", "Fadie", "Japan"), (r"honu ?加藤|honu kato|加藤珈琲|kato coffee", "Honu Kato Coffee", "Japan"),
    (r"saerin|mgpg|mogipoground", "Saerin (MGPG)", "South Korea"), (r"vela ethan|simple kaffa", "Vela Ethan / Simple Kaffa", "Taiwan"),
    (r"decameron", "Decameron Coffee", "China"), (r"terarosa|haksan", "Terarosa", "South Korea"),
    (r"^gsc ", "GSC International", "South Korea"), (r"orsir", "Orsir Coffee", "Taiwan"), (r"savaya", "Savaya Coffee", None),
    (r"list.{1,5}beisler", "List + Beisler", "Germany"), (r"elbgold", "elbgold", "Germany"),
    (r"nanjing eco|ecofarm coffee", "Nanjing Eco Farm", "China"), (r"coffee beyond borders", "Coffee Beyond Borders", None),
    (r"two hands full", "Two Hands Full", "Indonesia"), (r"common grounds", "Common Grounds", "Indonesia"),
    (r"bpc for", "BPC", "South Korea"), (r"al cafeci", "Al Cafeci", "Mexico"), (r"black knight", "Black Knight", None),
    (r"huracan", "Huracan Coffee", "Lithuania"), (r"linking coffee", "Linking Coffee", None), (r"cafeza", "Cafeza", None),
    (r"carmo trading|珈露梦", "Shanghai Carmo Trading", "China"), (r"aroma group|k\.v\.n", "Aroma Group (K.V.N.)", "Thailand"),
    (r"idle hands", "Idle Hands Roasting", None), (r"vivid", "Vivid Coffee", None), (r"eungubi|eungubicom", "Eungubi", "South Korea"),
    (r"pebble coffee", "Pebble Coffee", "Taiwan"), (r"onyx", "Onyx Coffee", None), (r"lavazza", "1895 by Lavazza", "Italy"),
    (r"glitch", "Glitch Coffee", "Japan"), (r"takamura", "Takamura Coffee", "Japan"), (r"supremo", "Supremo Coffee", "Germany"),
    (r"terraform|啟程|启程|komencu", "Terraform Coffee", None), (r"kakalove", "Kakalove Cafe", "Taiwan"), (r"^yn coffee", "YN Coffee", "China"),
    (r"typica", "Typica", "Japan"), (r"dongsuh", "Dongsuh Foods", "South Korea"), (r"time'?s club", "Time's Club", "Japan"), (r"libre roastery", "Libre Roastery", None),
    (r"full sweet", "Full Sweet Coffee", "Taiwan"), (r"xiamen doowell", "Xiamen Doowell", "China"),
    (r"tuku|karya tetangga", "Toko Kopi Tuku (PT Karya Tetangga Tuku)", "Indonesia"),
    (r"pt\.? ?indonesia specialty", "PT Indonesia Specialty Coffee", "Indonesia"), (r"dedikasi jiwa", "PT Dedikasi Jiwa Karya", "Indonesia"),
    (r"black sea corp", "Black Sea Corp", None), (r"paper swan", "Paper Swan", None), (r"momos", "Momos Coffee", "South Korea"),
]


def canonical(member):
    """Return (display name, matching key, country or None). 'A for B' is bought by A on behalf of B."""
    name, loc = split_location(member)
    low = name.lower()
    for pattern, canon, home in ALIASES:
        if re.search(pattern, low):
            return canon, canon.lower(), loc or home
    name = re.split(r"(?i)\s+(?:for|by)\s+(?=\w)", name)[0].strip() or name
    name, loc2 = split_location(name)
    loc = loc or loc2
    if loc is None and re.match(r"(?i)^pt\.? ", name):
        loc = "Indonesia"          # 'PT' is the Indonesian legal form
    return name, key(name), loc
