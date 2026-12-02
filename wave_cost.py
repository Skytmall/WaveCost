import pandas as pd
import numpy as np


def calculate_wave_cost(
    data,
    anchor_date,
    price_basis="typical",
):

    anchor_date = pd.Timestamp(
        anchor_date
    ).normalize()

    if not data["time"].eq(anchor_date).any():
        raise ValueError("指定日期沒有交易資料")

    result = data.loc[
        data["time"] >= anchor_date
    ].copy()

    result["typical_price"] = (
        result["high"]
        + result["low"]
        + result["close"]
    ) / 3

    price_basis = price_basis.lower()

    if price_basis in (
        "open",
        "high",
        "low",
        "close",
    ):

        result["cost_price"] = result[price_basis]

    elif price_basis == "typical":

        result["cost_price"] = result["typical_price"]

    elif price_basis == "ohlc4":

        result["cost_price"] = (
            result["open"]
            + result["high"]
            + result["low"]
            + result["close"]
        ) / 4

    else:

        raise ValueError(
            f"不支援的計價基準：{price_basis}"
        )

    result["estimated_amount"] = (
        result["cost_price"]
        * result["volume"]
    )

    result["cumulative_amount"] = (
        result["estimated_amount"].cumsum()
    )

    result["cumulative_volume"] = (
        result["volume"].cumsum()
    )

    result["AVWAP"] = (
        result["cumulative_amount"]
        / result["cumulative_volume"].replace(
            0,
            np.nan,
        )
    )

    return result
