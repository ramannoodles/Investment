# KWP Portfolio Monitor — Setup Guide

## Step 1 — Create your Telegram bot (5 min)

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts (pick any name/username)
3. BotFather gives you a **token** — looks like `7123456789:AAF...`  — copy it
4. Now get your chat ID:
   - Message your new bot anything (e.g. "hello")
   - Open this URL in your browser (replace YOUR_TOKEN):
     `https://api.telegram.org/botYOUR_TOKEN/getUpdates`
   - Find `"chat":{"id":XXXXXXX}` — that number is your **chat ID**

## Step 2 — Set up Supabase (10 min)

1. Go to supabase.com → New project
2. SQL Editor → paste and run `setup.sql`
3. Go to Project Settings → API → copy **Project URL** and **anon/public key**

## Step 3 — Set up GitHub repo

Your repo should contain:
```
monitor.py
requirements.txt
.github/
  workflows/
    kwp_monitor.yml
```

Add secrets at **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|--------|-------|
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_KEY` | Your Supabase anon key |
| `TELEGRAM_TOKEN` | Token from BotFather |
| `TELEGRAM_CHAT_ID` | Your numeric chat ID |
| `BUY_THRESHOLD` | `0.30` (30% MOS — optional) |
| `SELL_BUFFER` | `0.00` (alert when holding MOS goes negative — optional) |

## Step 4 — Test it

Go to **Actions tab → KWP Portfolio Monitor → Run workflow** to trigger manually.
Check the logs — you should see prices fetched and any current signals fired.
Your Telegram should receive a message if any company is currently triggering.

## What the alerts look like

**Buy signal** (watchlist company dropped to ≥30% MOS):
```
🟢 BUY SIGNAL — CROX
Crocs
Price: $79.13  |  Intrinsic: $157.00
MOS: +98.4% discount
Method: EPV  |  KWP Monitor
```

**Sell alert** (holding has gone above intrinsic value):
```
🔴 SELL ALERT — META
Meta Platforms
Price: $650.00  |  Intrinsic: $607.00
MOS: -6.6% (overvalued by 6.6%)
Method: GV  |  KWP Monitor
```

Alerts have a 24-hour cooldown per ticker so you won't get spammed.

## Upgrade to SMS later

When you're ready to add Twilio SMS, just add these 3 secrets and uncomment
the Twilio section in monitor.py — the rest of the logic stays identical.
