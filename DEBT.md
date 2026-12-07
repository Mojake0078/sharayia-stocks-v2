# Debt

Things that are known, measured, and deliberately not fixed. Each entry says what
was observed, what it costs, and what would settle it. An entry is removed only
when the thing is fixed or the question is answered.

---

## 1. Eight names in the universe have no price series at all

**Status:** open, unfixed, recorded 2026-12-07.
**Cost:** the report says "81 stocks". The indicator layer covers 73. Nothing in
the report tells the reader that eight of the 81 were never analysed, so the
coverage looks like a data delay instead of a gap.

Measured 2026-12-07, all 81 names in `data/df_final_complete.csv`:

| Symbol | Yahoo `<SYM>.CA` | Our trusted price | TradingView |
|---|---|---|---|
| GGRN | HTTP 404 | 0.99 | quoted, 4.2M shares traded |
| AMII | HTTP 404 | 8.37 | quoted, 2.6M shares |
| GOUR | HTTP 404 | 13.48 | quoted, 171K shares |
| KRDI | HTTP 404 | 0.335 | quoted, 80.5M shares |
| VERT | HTTP 404 | 3.19 | quoted, 465K shares |
| BONY | HTTP 404 | 4.06 | quoted, 1.2M shares |
| CRST | HTTP 404 | 1.02 | quoted, 172M shares |
| ORAS | series exists, rejected | 722.52 | quoted, 191K shares |

Two different causes in one group:

- **Seven symbols return 404.** Yahoo has no instrument behind that ticker. The
  names are not dead: TradingView's Egypt scanner quotes every one of them with
  real traded volume, in millions of shares for five of them. So the listing
  exists and the symbol mapping to Yahoo is what fails.
- **ORAS is not a missing symbol.** Yahoo returns 21 bars, but the last close is
  71.05 against our trusted 722.52, a 90.2% gap. `scripts/price_history.py`
  rejects it as a different instrument (`rejected_mismatch`) by design, and that
  is the right behaviour: a 10x gap means the series is not this stock's EGP
  price. So ORAS is a mapping problem of a different kind, and it must not be
  "fixed" by loosening the gap guard.

**Open question (for Mohamed, not for the pipeline):** are these eight delisted,
renamed, or is the symbol wrong? The answer changes the universe from 81 to
something smaller, and that is his call, not a code change.

**What would settle it:** the EGX listing page or an official symbol directory,
checked once for the eight. TradingView's `description` field already gives the
company name for each, which is enough to match against an official list.

**Do not:** backfill these from TradingView into the history layer. That would
mix two sources silently, and for ORAS it would import a series priced 10x wrong.
