"""Plain summary: small helper rules (cleaning addresses, measuring distance, spotting
supermarket branches) shared by the other scripts. You do not need to open this file."""
import re
import numpy as np
import pandas as pd

DROP = set("""N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST
ST STREET AVE AV AVENUE RD ROAD DR DRIVE BLVD BOULEVARD LN LANE CT COURT PL PLACE PKWY PARKWAY PKY PIKE TPKE TURNPIKE
HWY HIGHWAY CIR CIRCLE TER TERRACE WAY PLZ PLAZA SQ SQUARE THE AND""".split())
WORDNUM = {"ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4", "FIVE": "5", "SIX": "6", "SEVEN": "7",
           "EIGHT": "8", "NINE": "9", "TEN": "10"}
CUT = re.compile(r"[,#(;]|\b(?:STE|SUITE|UNIT|FLOOR|FL|FLR|BLDG|ROOM|RM|SPACE|SPC|P\.?O\.? BOX)\b\.?")


def address_key(addr, zip5):
    """House number + core street words + ZIP. Empty string when there is no house number."""
    a = str(addr or "").upper().strip()
    a = CUT.split(a)[0].replace(".", "").replace("'", "").replace("-", " ")
    t = [x for x in re.split(r"[^A-Z0-9]+", a) if x]
    if not t:
        return ""
    t[0] = WORDNUM.get(t[0], t[0])
    if not t[0][0].isdigit():
        return ""
    core = [x for x in t[1:] if x not in DROP]
    core = [re.sub(r"^(\d+)(ST|ND|RD|TH)$", r"\1", x) for x in core] or t[1:]
    return f"{t[0]}|{' '.join(core)}|{zip5}" if core else ""


# Store names. A chain name followed by a street word ("Kroger Drive Branch") is a street, not a store.
# Two store names (Hannaford, Shop 'n Save) are matched everywhere, including as street names, as a cautious choice.
_STREET = (r"(?! (?:ST|STREET|DR|DRIVE|RD|ROAD|AVE|AVENUE|LN|LANE|BLVD|BOULEVARD|SQ|SQUARE|CIR|CIRCLE|WAY|PKWY|LAKE|"
           r"ISLAND|CREEK|RUN|GROVE|FORK|FERRY|MILLS?)\b)")
_CHAINS = "|".join([
    r"KROGER", r"SAFEWAY", r"WAL[- ]?MART", r"ALBERTSON'?S?", r"SHAW'?S", r"PUBLIX", r"GIANT", r"FOOD LION", r"WINN[- ]?DIXIE", r"H-E-B", r"HEB",
    r"MEIJER", r"HY-?VEE", r"DILLONS", r"INGLES", r"RALPHS", r"VONS", r"FRED MEYER", r"KING SOOPERS", r"HARRIS TEETER", r"SHOP ?RITE", r"PATHMARK",
    r"PRICE CHOPPER", r"BIG Y", r"BI-?LO", r"JEWEL", r"DOMINICK'?S", r"WEGMANS?", r"TOM THUMB", r"RANDALL'?S", r"SCHNUCKS?", r"COSTCO", r"K-?MART",
    r"BASHA'?S'?", r"STATER BRO(?:S|THERS)", r"RALEY'?S'?", r"SAVE MART", r"LUCKY", r"CUB", r"WEIS", r"SUPER ?FRESH", r"GENUARDI'?S?", r"REDNER'?S",
    r"UKROP'?S", r"QFC", r"COUNTY MARKET", r"PIGGLY WIGGLY", r"IGA", r"SUPER ?VALU", r"FOODLAND", r"FRY'S", r"SAM'?S CLUB", r"BJ'S", r"CVS", r"HOME DEPOT",
    r"LOWE'?S(?: FOODS?)?", r"STAR MARKET", r"BROOKSHIRE'S", r"TOPS", r"MARKET BASKET", r"PICK '?N'? SAVE", r"A ?& ?P", r"MARTIN'S", r"HARVEYS",
    r"FAREWAY", r"HAGGEN", r"FARM FRESH", r"FOOD[- ]4[- ]LESS", r"CROSBY'S", r"WALGREENS?"])
_GENERIC = "|".join([
    r"SUPER ?MARKETS?", r"SUPER ?MKTS?", r"SUPER ?STORES?", r"SUPER ?CENTER", r"SUPER ?SAVER", r"SUPER ?(?:1|ONE) FOODS?", r"IN[- ]?STORE\d*", r"GROCERY", r"GROCERIES",
    r"FOOD ?(?:MART|FAIR|TOWN|CITY|STORES?|MARKETS?|GIANT|MAX|WAREHOUSE)", r"FOOD CENTER(?! DR)", r"(?:FESTIVAL|JUBILEE|JUBLIEE|HARVEST|ECONO|CREST|COSTAS|WHOLE|TOP) ?FOODS?",
    r"INSIDE (?!PAUL)[A-Z']+", r"RINI"])
_MIXED = "|".join([
    r"HANNAFORD", r"\bSTOP\W{0,3}(?:&|AND|N)?\W{0,3}SHOP\b", r"\bSHOP\W{0,3}(?:&|AND|N)\W{0,3}SAVE\b", r"@ ?GIANT", r"\w (?:ACME|MARTINS|BIG BEAR)(?= BRANCH| BKG| BANKING|$)",
    r"\w \(?SMITHS\)?(?= BRANCH|$)", r"MARTINS (?:SUPER|FOOD|HAGERSTOWN)", r"EDWARDS SUP", r"MARSH SUPER", r"TCF TARGET"])
RETAIL_NAME = re.compile(rf"\b(?:{_CHAINS})(?![\w']){_STREET}|\b(?:{_GENERIC})\b|{_MIXED}")


def is_retail_name(name):
    return bool(RETAIL_NAME.search(str(name or "").upper()))


def miles(lat1, lon1, lat2, lon2):
    a, b, c, e = (np.radians(np.asarray(x, dtype=float)) for x in (lat1, lon1, lat2, lon2))
    h = np.sin((c - a) / 2) ** 2 + np.cos(a) * np.cos(c) * np.sin((e - b) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def survey_year(dates):
    """The 30 June survey on or after a date (3 July 2004 belongs to the 2005 survey)."""
    return dates.dt.year + (dates.dt.month > 6).astype("Int64")


def short_move_limit(in_metro, in_principal_city):
    """Short-distance relocation limits in miles, from 12 CFR 5.3."""
    return np.where(in_principal_city, 1000 / 5280, np.where(in_metro, 1.0, 2.0))
