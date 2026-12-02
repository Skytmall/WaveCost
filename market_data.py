import pandas as pd
import numpy as np
import yfinance as yf


def load_market_data(symbol, years=5):

    symbol = symbol.strip().upper()

    if not symbol:
        raise ValueError("請輸入股票代碼")

    if symbol.isdigit():
        candidates = [
            f"{symbol}.TW",
            f"{symbol}.TWO",
        ]
    else:
        candidates = [symbol]

    start = (
        pd.Timestamp.today().normalize()
        - pd.DateOffset(years=years)
    ).strftime("%Y-%m-%d")

    errors = []

    for ticker in candidates:

        try:

            data = yf.Ticker(ticker).history(
                start=start,
                interval="1d",
                auto_adjust=False,
                timeout=20,
            )

            if data.empty:
                raise ValueError("查無行情資料")

            data.index = pd.DatetimeIndex(data.index)

            if data.index.tz is not None:
                data.index = data.index.tz_localize(None)

            data.index = data.index.normalize()

            data = data.rename(columns=str.lower)
            data.index.name = "time"
            data = data.reset_index()

            columns = [
                "time",
                "open",
                "high",
                "low",
                "close",
                "volume",
            ]

            data = data[columns].copy()

            for col in columns[1:]:
                data[col] = pd.to_numeric(
                    data[col],
                    errors="coerce",
                )

            data = data.replace(
                [np.inf, -np.inf],
                np.nan,
            )

            data = data.dropna(subset=columns)

            data = data[
                (data["volume"] >= 0)
                & (data["open"] > 0)
                & (data["close"] > 0)
                & (data["low"] > 0)
                & (data["high"] >= data["low"])
            ]

            data["time"] = data["time"].astype(
                "datetime64[ns]"
            )

            data = (
                data.sort_values("time")
                .drop_duplicates("time", keep="last")
                .reset_index(drop=True)
            )

            if data.empty:
                raise ValueError("沒有有效行情資料")

            return ticker, data

        except Exception as exc:
            errors.append(f"{ticker}: {exc}")

    raise RuntimeError("\n".join(errors))
