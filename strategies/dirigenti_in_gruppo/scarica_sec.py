"""Scarica dal sito ufficiale della SEC gli acquisti di azioni fatti da dirigenti e consiglieri
(moduli Form 4, 2006-2026) e ne fa un unico file piccolo: acquisti_sec.zip nella cartella Download.

Non compra niente e non tocca IBKR. L'email che scrivi va solo alla SEC, come contatto,
e non viene salvata da nessuna parte. Se si interrompe, rilancialo: riprende da dove era.
"""
import csv
import io
import os
import subprocess
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime

BASE = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/"
NUOVA = "https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/"
DOWNLOAD = os.path.expanduser("~/Downloads")
LAVORO = os.path.join(DOWNLOAD, "acquisti_sec_lavoro")
FINALE = os.path.join(DOWNLOAD, "acquisti_sec.zip")
COLONNE = ["deposito", "simbolo", "societa", "persona", "nome", "ruolo", "giorni", "dollari",
           "prezzo", "titolo"]
csv.field_size_limit(10 ** 8)


def data(testo):
    try:
        return datetime.strptime(testo.strip()[:11], "%d-%b-%Y").date()
    except ValueError:
        return None


def numero(testo):
    try:
        return float(testo)
    except (TypeError, ValueError):
        return 0.0


def tabella(z, nome):
    for n in z.namelist():
        if n.upper().endswith(nome + ".TSV"):
            return csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8", "replace"),
                                  delimiter="\t", quoting=csv.QUOTE_NONE)
    sys.exit(f"Nel file manca la tabella {nome}: contiene {z.namelist()}")


def riduci(percorso):
    """Tiene solo acquisti sul mercato (codice P) di dirigenti e consiglieri."""
    conta, gruppi = Counter(), defaultdict(lambda: [0.0, 0.0, ""])
    with zipfile.ZipFile(percorso) as z:
        for t in tabella(z, "NONDERIV_TRANS"):
            if t["TRANS_CODE"].strip() != "P" or t["TRANS_ACQUIRED_DISP_CD"].strip() != "A":
                continue
            conta["acquisti P"] += 1
            azioni, prezzo = numero(t["TRANS_SHARES"]), numero(t["TRANS_PRICEPERSHARE"])
            giorno = data(t["TRANS_DATE"])
            if azioni <= 0 or prezzo <= 0 or giorno is None:
                conta["senza prezzo o data"] += 1
                continue
            g = gruppi[t["ACCESSION_NUMBER"], giorno, t["SECURITY_TITLE"].strip()[:40]]
            g[0] += azioni
            g[1] += azioni * prezzo
        chi = {}
        for o in tabella(z, "REPORTINGOWNER"):
            ruolo = o["RPTOWNER_RELATIONSHIP"].upper()
            if "OFFICER" in ruolo or "DIRECTOR" in ruolo:
                chi.setdefault(o["ACCESSION_NUMBER"], []).append(
                    (o["RPTOWNERCIK"].strip(), o["RPTOWNERNAME"].strip(), ruolo.strip()))
        moduli = {s["ACCESSION_NUMBER"]: s for s in tabella(z, "SUBMISSION")}
    righe = []
    for (codice, giorno, titolo), (azioni, dollari, _) in gruppi.items():
        s = moduli.get(codice)
        if s is None or s["DOCUMENT_TYPE"].strip() != "4":
            conta["altri moduli"] += 1
            continue
        if codice not in chi:
            conta["non dirigenti"] += 1
            continue
        deposito = data(s["FILING_DATE"])
        if deposito is None or dollari < 1000:
            conta["sotto 1000 dollari"] += 1
            continue
        for persona, nome, ruolo in chi[codice][:3]:
            righe.append([deposito.isoformat(), s["ISSUERTRADINGSYMBOL"].strip(),
                          s["ISSUERCIK"].strip(), persona, nome, ruolo, (deposito - giorno).days,
                          round(dollari), round(dollari / azioni, 4), titolo])
        conta["tenuti"] += 1
    return sorted(righe), conta


def main():
    print("Scarico gli acquisti dei dirigenti dal sito della SEC (circa 1 GB in tutto,")
    print("ma i file grandi vengono cancellati man mano).\n")
    contatto = input("Scrivi la tua email (la SEC la chiede come contatto) e premi Invio: ").strip()
    if "@" not in contatto:
        sys.exit("Serve un indirizzo email. Rilancia il programma.")
    os.makedirs(LAVORO, exist_ok=True)
    trimestri = [(a, q) for a in range(2006, 2027) for q in (1, 2, 3, 4) if (a, q) != (2026, 4)]
    for k, (anno, q) in enumerate(trimestri, 1):
        uscita = os.path.join(LAVORO, f"{anno}q{q}.csv")
        if os.path.exists(uscita):
            continue
        nome = f"{anno}q{q}_form345.zip"
        temporaneo = os.path.join(LAVORO, nome)
        indirizzo = (NUOVA if (anno, q) >= (2026, 2) else BASE) + nome
        for tentativo in range(3):
            esito = subprocess.run(["curl", "-sS", "-f", "-m", "180", "-A",
                                    f"Personal research {contatto}", "-o", temporaneo, indirizzo],
                                   capture_output=True, text=True)
            if esito.returncode == 0 and zipfile.is_zipfile(temporaneo):
                break
            time.sleep(5 * (tentativo + 1))
        else:
            sys.exit(f"\nNon riesco a scaricare {nome}: {esito.stderr.strip() or 'file non valido'}\n"
                     "Mandami questo messaggio.")
        righe, conta = riduci(temporaneo)
        with open(uscita + ".tmp", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(COLONNE)
            w.writerows(righe)
        with open(os.path.join(LAVORO, "conteggi.txt"), "a", encoding="utf-8") as f:
            f.write(f"{anno}q{q} {dict(conta)}\n")
        os.replace(uscita + ".tmp", uscita)
        os.remove(temporaneo)
        print(f"{k:2d} di {len(trimestri)}  {anno} trimestre {q}: {conta['tenuti']} acquisti")
        time.sleep(0.5)
    with zipfile.ZipFile(FINALE, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(LAVORO)):
            if n.endswith((".csv", ".txt")):
                z.write(os.path.join(LAVORO, n), n)
    print(f"\nFATTO. File pronto: {FINALE} ({os.path.getsize(FINALE) / 1e6:.1f} MB)")
    print("Allegalo nella chat.")


if __name__ == "__main__":
    main()
