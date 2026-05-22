import requests
import time
import os
from datetime import datetime

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "YOUR_DISCORD_WEBHOOK_HERE")
TWELVEDATA_API_KEY  = os.getenv("TWELVEDATA_API_KEY",  "YOUR_API_KEY_HERE")

SYMBOL   = "XAU/USD"
INTERVAL = "15min"

def get_price_data():
    url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol":   SYMBOL,
        "interval": INTERVAL,
        "outputsize": 60,
        "apikey":   TWELVEDATA_API_KEY,
    }
    r = requests.get(url, params=params, timeout=10)
    data = r.json()
    if "values" not in data:
        print("API error:", data)
        return None
    closes = [float(v["close"]) for v in reversed(data["values"])]
    return closes

def ema(prices, period):
    k = 2 / (period + 1)
    result = [sum(prices[:period]) / period]
    for p in prices[period:]:
        result.append(p * k + result[-1] * (1 - k))
    return result

def rsi(prices, period=14):
    gains, losses = [], []
    for i in range(1, len(prices)):
        diff = prices[i] - prices[i-1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    rs_list = []
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period-1) + gains[i]) / period
        avg_loss = (avg_loss * (period-1) + losses[i]) / period
        rs = avg_gain / avg_loss if avg_loss != 0 else 100
        rs_list.append(100 - 100 / (1 + rs))
    return rs_list

def send_discord(signal, price, rsi_val, ema20_val, ema50_val):
    is_buy  = signal == "BUY"
    color   = 0x2ECC71 if is_buy else 0xE74C3C
    emoji   = "🟢" if is_buy else "🔴"
    now     = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    payload = {
        "embeds": [{
            "title":       f"{emoji}  {signal} Signal — XAUUSD",
            "description": f"EMA 20/50 crossover detected on 15m chart",
            "color":       color,
            "fields": [
                {"name": "💰 Price",    "value": f"**${price:,.3f}**",         "inline": True},
                {"name": "📊 RSI (14)", "value": f"**{rsi_val:.1f}**",         "inline": True},
                {"name": "📈 EMA 20",   "value": f"{ema20_val:,.3f}",          "inline": True},
                {"name": "📉 EMA 50",   "value": f"{ema50_val:,.3f}",          "inline": True},
                {"name": "⏰ Time",     "value": now,                           "inline": False},
            ],
            "footer": {"text": "Forex Signal Bot  •  15m  •  EMA 20/50 + RSI"},
        }]
    }
    r = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
    print(f"Discord sent: {signal} @ {price:.3f} — status {r.status_code}")

def main():
    print("Forex Signal Bot started...")
    last_signal = None

    while True:
        try:
            closes = get_price_data()
            if closes and len(closes) >= 52:
                ema20 = ema(closes, 20)
                ema50 = ema(closes, 50)
                rsi_vals = rsi(closes)

                e20_prev, e20_curr = ema20[-2], ema20[-1]
                e50_prev, e50_curr = ema50[-2], ema50[-1]
                rsi_curr = rsi_vals[-1]
                price    = closes[-1]

                signal = None
                if e20_prev < e50_prev and e20_curr > e50_curr and rsi_curr < 70:
                    signal = "BUY"
                elif e20_prev > e50_prev and e20_curr < e50_curr and rsi_curr > 30:
                    signal = "SELL"

                if signal and signal != last_signal:
                    send_discord(signal, price, rsi_curr, e20_curr, e50_curr)
                    last_signal = signal
                else:
                    print(f"[{datetime.utcnow().strftime('%H:%M')}] No signal — Price: {price:.3f} | RSI: {rsi_curr:.1f} | EMA20: {e20_curr:.3f} | EMA50: {e50_curr:.3f}")

        except Exception as e:
            print(f"Error: {e}")

        time.sleep(900)  # รอ 15 นาที

if __name__ == "__main__":
    main()
