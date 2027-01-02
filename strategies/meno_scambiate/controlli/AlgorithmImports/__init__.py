from datetime import timedelta, datetime
class Resolution: DAILY = 1
class N: 
    def __init__(s, **k): s.__dict__.update(k)
class QCAlgorithm:
    def __init__(s): s.universe_settings = N(resolution=None); s.righe = []; s.is_warming_up = True; s.risk_free_interest_rate_model = N(get_interest_rate=lambda t: .015)
    def set_start_date(s, *a): s.inizio = datetime(*a)
    def set_end_date(s, *a): s.fine = datetime(*a)
    def set_cash(s, x): pass
    def add_equity(s, t, r): return N(symbol=t)
    def add_universe(s, f): s.f = f
    def set_warm_up(s, d): s.caldo = d
    def log(s, t): s.righe.append(t)
