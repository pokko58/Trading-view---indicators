"""Da acquisti_sec (uscita di scarica_sec.py) ai file annuali letti da QuantConnect.
Uso: python3 -I riduci.py CARTELLA_CSV CARTELLA_USCITA
Riga: data di deposito, titolo, persona, giorni tra acquisto e deposito, dollari, prezzo medio"""
import sys, csv, re, glob, os
from datetime import date
from collections import Counter, defaultdict
ENTE = re.compile(r"\b(LLC|LP|LLP|L P|L L C|INC|CORP|CORPORATION|LTD|FUNDS?|PARTNERS|PARTNERSHIP|CAPITAL|TRUST|HOLDINGS?|MANAGEMENT|GROUP|INVEST\w*|ADVISORS?|ADVISERS?|ASSOCIATES|PLC|COMPANY|GMBH|ESOP|FOUNDATION|VENTURES?|EQUITY|SECURITIES|BANCORP)\b")
def simboli(x):
    x = re.sub(r"\.(OB|PK|OTC\w*|BB)\b|\(OB\)", " ", x.upper())
    x = re.sub(r"\b(NYSE\s?MKT|NYSE\s?AMERICAN|NYSE\s?ARCA|NYSE|NASDAQ\w*|NASD|AMEX|OTC\w*|TSX\w*|CLASS [ABC])\b\s*[:\-]?", " ", x)
    if re.search(r"\bN\s*/\s*A\b|\bNONE\b", x): return []
    v = []
    for p in re.split(r"[,;/&()\[\]\"]|\bAND\b|\bOR\b|\s{1,}|-(?=[A-Z]{3})", x):
        p = re.sub(r"[^A-Z0-9]", "", p)
        if 1 <= len(p) <= 6 and p not in ("NA", "COM") and not p.isdigit() and p not in v: v.append(p)
    return v[:2]
R = []
for f in glob.glob(sys.argv[1] + "/*.csv"): R += csv.DictReader(open(f, encoding="utf-8"))
R.sort(key=lambda r: r["deposito"])
C = Counter(); ultimo = {}; visti = set(); anni = defaultdict(set)
for r in R:
    C["totale"] += 1
    s = simboli(r["simbolo"]); dep = date.fromisoformat(r["deposito"])
    if s: ultimo[r["societa"]] = (dep, s)
    elif r["societa"] in ultimo and (dep - ultimo[r["societa"]][0]).days <= 365:
        s = ultimo[r["societa"]][1]; C["simbolo ripreso"] += 1
    if not s: C["senza simbolo"] += 1; continue
    if re.search(r"PREF|NOTE|WARRANT|DEBENT|BOND|SERIES [A-Z]\b.*STOCK, SERIES", r["titolo"].upper()): C["non azioni"] += 1; continue
    if not 0 <= int(r["giorni"]) <= 10: C["deposito tardivo"] += 1; continue
    nome = " ".join(re.sub(r"[.,]", " ", r["nome"].upper()).split())
    if ENTE.search(nome): C["fondi e societa"] += 1; continue
    # stesso modulo firmato da piu' persone: e' un solo acquisto, conta la prima
    k = (r["deposito"], r["societa"], r["giorni"], r["dollari"], r["prezzo"])
    if k in visti: C["doppioni"] += 1; continue
    visti.add(k); C["tenuti"] += 1
    for x in s: anni[r["deposito"][:4]].add(f"{r['deposito'].replace('-', '')},{x},{int(r['persona'])},{r['giorni']},{r['dollari']},{float(r['prezzo']):.4f}".rstrip("0").rstrip("."))
os.makedirs(sys.argv[2], exist_ok=True)
for a, L in anni.items(): open(f"{sys.argv[2]}/{a}.csv", "w").write("\n".join(sorted(L)) + "\n")
print(dict(C)); print({a: len(L) for a, L in sorted(anni.items())})
