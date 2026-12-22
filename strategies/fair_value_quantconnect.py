# region imports
from AlgorithmImports import *
import math
from typing import List, Dict
# endregion


class Candidate:
    """Snapshot of one stock's valuation metrics at selection time."""

    def __init__(self, symbol: Symbol, price: float, fair_value: float,
                 upside: float, fundamental_ok: bool, passing: bool) -> None:
        self.symbol = symbol
        self.price = price
        self.fair_value = fair_value
        self.upside = upside
        self.fundamental_ok = fundamental_ok
        self.passing = passing


class PositionPlan:
    """Entry-time risk plan for a held stock."""

    def __init__(self, fair_value: float, stop_price: float) -> None:
        self.fair_value = fair_value
        self.stop_price = stop_price


class SelectionData:
    """Per-symbol RSI(14) and MACD(12,26,9) fed the daily selection price."""

    def __init__(self, algorithm: QCAlgorithm, f: Fundamental) -> None:
        self._algorithm = algorithm
        self._price_scale_factor = f.price_scale_factor
        self.rsi = RelativeStrengthIndex(14)
        self.macd = MovingAverageConvergenceDivergence(12, 26, 9)
        self.crossover = False

    def update(self, f: Fundamental) -> bool:
        if f.price_scale_factor != self._price_scale_factor:
            # Split or dividend: reset and rewarm with split-adjusted history.
            self._price_scale_factor = f.price_scale_factor
            self.rsi.reset()
            self.macd.reset()
            history = self._algorithm.history[TradeBar](
                f.symbol,
                self.macd.warm_up_period,
                Resolution.DAILY,
                data_normalization_mode=DataNormalizationMode.SCALED_RAW)
            for bar in history:
                self.rsi.update(bar.end_time, bar.close)
                self.macd.update(bar.end_time, bar.close)

        prev_macd = self.macd.current.value
        prev_signal = self.macd.signal.current.value
        # Non-short-circuit so both indicators advance every bar.
        ready = self.rsi.update(f.end_time, f.price) & self.macd.update(f.end_time, f.price)
        if not ready:
            return False
        self.crossover = (self.macd.current.value > self.macd.signal.current.value
                          and prev_macd <= prev_signal)
        return True


class FairValueValueAlgorithm(QCAlgorithm):
    """Quality + value screen on US equities with momentum-confirmed entries.

    Fundamental filters: ROIC > 15%, FCF margin > 10%, FCF yield > 5%,
    Net Debt/EBITDA < 2, 5Y revenue CAGR > 8%, P/E < 20.
    Entry: price < 75% of fair value (fair value = TTM EPS x target P/E 20),
    confirmed by RSI(14) < 45 and a MACD bullish crossover.
    Exit: fair value reached, or stop loss = 1/3 of the upside potential.
    """

    _max_positions = 10
    _target_pe = 20.0
    _entry_discount = 0.75
    _stop_fraction = 1.0 / 3.0

    _candidates: Dict[Symbol, Candidate] = {}
    _plans: Dict[Symbol, PositionPlan] = {}
    _selection_data: Dict[Symbol, SelectionData] = {}
    _debug_count = 0

    def initialize(self) -> None:
        # Last 10 years: 2016-09-13 -> present.
        self.set_start_date(2016, 9, 13)
        self.set_cash(100000)
        self.settings.seed_initial_prices = True
        # Cash buffer so entries are never rejected for buying power.
        self.settings.free_portfolio_value_percentage = 0.05
        self.universe_settings.resolution = Resolution.DAILY

        self._universe = self.add_universe(self._select_assets)
        # MACD(12,26,9) is the longest warm-up: 35 daily bars.
        self.set_warm_up(40, Resolution.DAILY)

        # Monthly review: refresh fair values / stops, drop names whose
        # fundamentals deteriorated.
        self.schedule.on(
            self.date_rules.month_start("SPY"),
            self.time_rules.at(10, 0),
            self._monthly_review,
        )
        # Daily entries when the full screen (fundamentals + RSI + MACD) passes.
        self.schedule.on(
            self.date_rules.every_day("SPY"),
            self.time_rules.at(11, 0),
            self._daily_entries,
        )
        # Daily exit check (fair value reached or stop hit).
        self.schedule.on(
            self.date_rules.every_day("SPY"),
            self.time_rules.at(15, 0),
            self._check_exits,
        )

    def _select_assets(self, fundamentals: List[Fundamental]) -> List[Symbol]:
        if self.is_warming_up:
            return []

        # Single-stock test: Microsoft only.
        fundamentals = [f for f in fundamentals if f.symbol.value == "MSFT"]
        if not fundamentals:
            return []

        # Lifecycle cleanup for symbols that left the dataset.
        for symbol in list(self._selection_data.keys() - {f.symbol for f in fundamentals}):
            del self._selection_data[symbol]

        self._candidates = {}
        for f in fundamentals:
            selection = self._selection_data.get(f.symbol)
            if selection is None:
                selection = self._selection_data[f.symbol] = SelectionData(self, f)
            indicators_ready = selection.update(f)

            pe = f.valuation_ratios.pe_ratio
            roic = f.operation_ratios.roic.one_year
            fcf_margin = f.operation_ratios.fcf_sales_ratio.one_year
            fcf_yield = f.valuation_ratios.fcf_yield
            revenue_cagr = f.operation_ratios.regression_growth_operating_revenue_5_years.value
            bs = f.financial_statements.balance_sheet
            total_debt = (bs.current_debt_and_capital_lease_obligation.twelve_months
                          + bs.long_term_debt_and_capital_lease_obligation.twelve_months)
            cash = bs.cash_and_cash_equivalents.twelve_months
            ebitda = f.financial_statements.income_statement.ebitda.twelve_months

            if f.market_cap < 1_000_000_000 or f.price < 5.0 or f.dollar_volume < 5_000_000:
                continue
            values = (pe, roic, fcf_margin, fcf_yield, revenue_cagr,
                      total_debt, cash, ebitda)
            if not all(math.isfinite(v) for v in values):
                continue

            fair_value = f.price * self._target_pe / pe if pe > 0 else 0.0
            upside = fair_value / f.price - 1.0 if fair_value > 0 else 0.0
            fundamental_ok = (0.0 < pe < self._target_pe
                              and roic > 0.15
                              and fcf_margin > 0.10
                              and fcf_yield > 0.05
                              and revenue_cagr > 0.08
                              and ebitda > 0
                              and (total_debt - cash) / ebitda < 2.0)
            entry_ok = (fundamental_ok
                        and f.price < self._entry_discount * fair_value
                        and indicators_ready
                        and selection.rsi.current.value < 45.0
                        and selection.crossover)
            self._candidates[f.symbol] = Candidate(f.symbol, f.price, fair_value,
                                                   upside, fundamental_ok, entry_ok)

            # Diagnostics: sample MSFT fundamentals roughly once a year.
            self._debug_count += 1
            if f.symbol.value == "MSFT" and self._debug_count % 250 == 0:
                net_debt_ebitda = (total_debt - cash) / ebitda if ebitda > 0 else float("inf")
                rsi = selection.rsi.current.value if indicators_ready else float("nan")
                self.log(f"MSFT {f.end_time:%Y-%m-%d} price={f.price:.1f} "
                         f"pe={pe:.1f} roic={roic:.3f} fcf_margin={fcf_margin:.3f} "
                         f"fcf_yield={fcf_yield:.3f} cagr={revenue_cagr:.3f} "
                         f"nd_ebitda={net_debt_ebitda:.2f} mcap_B={f.market_cap/1e9:.0f} "
                         f"fv={fair_value:.1f} upside={upside:.2f} "
                         f"fnd_ok={fundamental_ok} rsi={rsi:.1f} cross={selection.crossover}")

        # Held names always stay subscribed so the exit rules keep working.
        held = [s for s in self._plans if self.portfolio[s].invested]
        ranked = sorted((c for c in self._candidates.values() if c.passing),
                        key=lambda c: c.upside, reverse=True)
        targets = list(dict.fromkeys(held + [c.symbol for c in ranked]))
        return targets[:self._max_positions]

    def _monthly_review(self) -> None:
        for symbol in list(self._plans):
            holding = self.portfolio[symbol]
            if not holding.invested:
                del self._plans[symbol]
                continue
            candidate = self._candidates.get(symbol)
            if candidate is None:
                # No fresh fundamentals (delisted / coverage dropped).
                self.liquidate(symbol)
                del self._plans[symbol]
                continue
            plan = self._plans[symbol]
            # Refresh fair value, ratchet the stop upward only.
            plan.fair_value = max(plan.fair_value, candidate.fair_value)
            new_stop = candidate.price * (1.0 - candidate.upside * self._stop_fraction)
            plan.stop_price = max(plan.stop_price, new_stop)
            if not candidate.fundamental_ok:
                self.liquidate(symbol)
                del self._plans[symbol]

    def _daily_entries(self) -> None:
        held_count = sum(1 for s in self._plans if self.portfolio[s].invested)
        free_slots = self._max_positions - held_count
        if free_slots <= 0:
            return
        new_candidates = sorted(
            (c for c in self._candidates.values()
             if c.passing and not self.portfolio[c.symbol].invested
             and c.symbol not in self._plans),
            key=lambda c: c.upside, reverse=True)
        for candidate in new_candidates[:free_slots]:
            # Never order against a security with missing / zero price data.
            if self.securities[candidate.symbol].price <= 0:
                continue
            stop = candidate.price * (1.0 - candidate.upside * self._stop_fraction)
            self._plans[candidate.symbol] = PositionPlan(candidate.fair_value, stop)
            # Single-stock test: deploy the full capital to MSFT.
            self.set_holdings(candidate.symbol, 1.0)

    def _check_exits(self) -> None:
        for symbol in list(self._plans):
            holding = self.portfolio[symbol]
            if not holding.invested:
                del self._plans[symbol]
                continue
            price = self.securities[symbol].price
            if price <= 0:
                # Zero price means missing / corrupt data: try to exit and
                # stop managing this name rather than holding it blind.
                self.liquidate(symbol)
                del self._plans[symbol]
                continue
            plan = self._plans[symbol]
            if price <= plan.stop_price or price >= plan.fair_value:
                self.liquidate(symbol)
                del self._plans[symbol]
