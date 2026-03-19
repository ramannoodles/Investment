"""
KWP Portfolio Monitor — Telegram Edition
Runs via GitHub Actions on a schedule. Fetches live prices via Yahoo Finance,
updates Supabase, and sends Telegram push notifications for buy/sell signals.

GitHub Secrets required (Settings → Secrets and variables → Actions):
  SUPABASE_URL        https://your-project.supabase.co
  SUPABASE_KEY        your supabase anon key
  TELEGRAM_TOKEN      bot token from @BotFather
  TELEGRAM_CHAT_ID    your personal chat ID (see SETUP.md)
  BUY_THRESHOLD       0.30   (optional, defaults to 30% MOS)
  SELL_BUFFER         0.00   (optional, alert when holding MOS goes negative)

Local dev — create a .env file with the same keys:
  pip install yfinance supabase requests python-dotenv
  python monitor.py
"""

import os
import logging
import requests
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger(__name__)

SUPABASE_URL      = os.getenv("SUPABASE_URL")
SUPABASE_KEY      = os.getenv("SUPABASE_KEY")
TELEGRAM_TOKEN    = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID  = os.getenv("TELEGRAM_CHAT_ID")
BUY_THRESHOLD     = float(os.getenv("BUY_THRESHOLD", "0.30"))
SELL_BUFFER       = float(os.getenv("SELL_BUFFER",   "0.00"))
ALERT_COOLDOWN_H  = 24

def send_telegram(message: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        log.warning("Telegram credentials not set — skipping")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        resp = requests.post(url, json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML"
        }, timeout=10)
        resp.raise_for_status()
        log.info(f"Telegram sent OK")
    except Exception as e:
        log.error(f"Telegram failed: {e}")

def format_buy_alert(company, price, mos):
    return (
        f"🟢 <b>BUY SIGNAL — {company['ticker']}</b>\n"
        f"{company['name']}\n"
        f"Price: <b>${price:.2f}</b>  |  Intrinsic: ${company['intrinsic_value']:.2f}\n"
        f"MOS: <b>+{mos*100:.1f}%</b> discount\n"
        f"Method: {company['val_metr']}  |  KWP Monitor"
    )

def format_sell_alert(company, price, mos):
    return (
        f"🔴 <b>SELL ALERT — {company['ticker']}</b>\n"
        f"{company['name']}\n"
        f"Price: <b>${price:.2f}</b>  |  Intrinsic: ${company['intrinsic_value']:.2f}\n"
        f"MOS: <b>{mos*100:.1f}%</b> (overvalued by {abs(mos)*100:.1f}%)\n"
        f"Method: {company['val_metr']}  |  KWP Monitor"
    )

def get_db():
    from supabase import create_client
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def already_alerted(db, ticker, alert_type):
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=ALERT_COOLDOWN_H)).isoformat()
    result = (
        db.table("alerts").select("id")
        .eq("ticker", ticker).eq("alert_type", alert_type)
        .gte("sent_at", cutoff).limit(1).execute()
    )
    return len(result.data) > 0

def log_alert(db, ticker, alert_type, price, mos, message):
    db.table("alerts").insert({
        "ticker": ticker, "alert_type": alert_type,
        "price": price, "mos": mos, "message": message
    }).execute()

def fetch_prices(tickers):
    import yfinance as yf
    prices = {}
    try:
        data = yf.download(tickers, period="1d", interval="1m", progress=False, auto_adjust=True)
        if data.empty:
            return prices
        close = data["Close"]
        for ticker in tickers:
            try:
                prices[ticker] = round(float(close[ticker].dropna().iloc[-1]), 4)
            except:
                pass
    except Exception as e:
        log.error(f"Price fetch failed: {e}")
    return prices

def compute_mos(intrinsic, price):
    if not intrinsic or not price or intrinsic <= 0 or price <= 0:
        return None
    return round((intrinsic / price) - 1, 4)

def run():
    log.info("=== KWP Monitor starting ===")
    db = get_db()

    companies = db.table("companies").select("*").execute().data
    log.info(f"Loaded {len(companies)} companies")
    if not companies:
        log.warning("No companies — run setup.sql first")
        return

    tickers = [c["ticker"] for c in companies]
    prices  = fetch_prices(tickers)
    log.info(f"Got {len(prices)}/{len(tickers)} prices")

    alerts_sent = []

    for company in companies:
        ticker     = company["ticker"]
        price      = prices.get(ticker)
        if price is None:
            continue

        mos        = compute_mos(company.get("intrinsic_value"), price)
        is_holding = company.get("is_holding", False)

        db.table("companies").update({
            "current_price": price, "mos": mos,
            "price_updated_at": datetime.utcnow().isoformat()
        }).eq("ticker", ticker).execute()

        db.table("price_history").insert({
            "ticker": ticker, "price": price, "mos": mos
        }).execute()

        if mos is None:
            continue

        if is_holding and mos <= SELL_BUFFER:
            if not already_alerted(db, ticker, "SELL"):
                msg = format_sell_alert(company, price, mos)
                send_telegram(msg)
                log_alert(db, ticker, "SELL", price, mos, msg)
                alerts_sent.append(f"SELL {ticker} @ ${price:.2f} ({mos*100:.1f}%)")

        elif not is_holding and mos >= BUY_THRESHOLD:
            if not already_alerted(db, ticker, "BUY"):
                msg = format_buy_alert(company, price, mos)
                send_telegram(msg)
                log_alert(db, ticker, "BUY", price, mos, msg)
                alerts_sent.append(f"BUY  {ticker} @ ${price:.2f} (+{mos*100:.1f}%)")

    log.info(f"Done. {len(alerts_sent)} alert(s) sent.")
    for a in alerts_sent:
        log.info(f"  → {a}")
    log.info("=== KWP Monitor done ===\n")

if __name__ == "__main__":
    run()
