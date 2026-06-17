"""成本预测引擎：SMA、EMA、双 EMA、线性回归、集成。"""

from datetime import date, datetime, timedelta
from statistics import mean, stdev
from typing import Any

from src.core.database import Database


def _get_daily_costs(db: Database) -> list[tuple[str, float]]:
    """Fetch ordered (date, total_cost_rmb) from daily_aggregates."""
    rows = db.fetch_all("""
        SELECT date, total_cost_rmb
        FROM daily_aggregates
        ORDER BY date ASC
    """)
    return [(r["date"], r["total_cost_rmb"]) for r in rows]


def _generate_forecast_dates(last_date: str, forecast_days: int) -> list[str]:
    """Generate forecast dates starting from the day after last_date."""
    try:
        base = datetime.strptime(last_date, "%Y-%m-%d")
    except (ValueError, AttributeError):
        base = datetime.now()
    return [(base + timedelta(days=i + 1)).strftime("%Y-%m-%d") for i in range(forecast_days)]


def predict_sma(db: Database, window: int = 7, forecast_days: int = 7) -> list[dict]:
    """Simple Moving Average forecast."""
    costs = _get_daily_costs(db)
    if len(costs) < 3:
        return _insufficient("sma")

    values = [c[1] for c in costs]
    last_date = costs[-1][0]
    forecast_dates = _generate_forecast_dates(last_date, forecast_days)

    predictions = []
    recent = values[-window:] if len(values) >= window else values
    for i, fdate in enumerate(forecast_dates):
        pred = mean(recent)
        predictions.append({
            "day_offset": i + 1,
            "date": fdate,
            "predicted_cost": round(pred, 6),
            "ci_lower": round(max(0, pred * 0.85), 6),
            "ci_upper": round(pred * 1.15, 6),
            "method": "sma",
        })
    return predictions


def predict_ema(db: Database, alpha: float = 0.3, forecast_days: int = 7) -> list[dict]:
    """Single Exponential Smoothing forecast."""
    costs = _get_daily_costs(db)
    if len(costs) < 3:
        return _insufficient("ema")

    values = [c[1] for c in costs]
    level = mean(values[:min(7, len(values))])
    for v in values:
        level = alpha * v + (1 - alpha) * level

    last_date = costs[-1][0]
    forecast_dates = _generate_forecast_dates(last_date, forecast_days)

    predictions = []
    for i, fdate in enumerate(forecast_dates):
        predictions.append({
            "day_offset": i + 1,
            "date": fdate,
            "predicted_cost": round(level, 6),
            "ci_lower": round(max(0, level * 0.85), 6),
            "ci_upper": round(level * 1.15, 6),
            "method": "ema",
        })
    return predictions


def predict_double_ema(db: Database, alpha: float = 0.3, beta: float = 0.1,
                       forecast_days: int = 7) -> list[dict]:
    """Double Exponential Smoothing (Holt's linear trend) forecast."""
    costs = _get_daily_costs(db)
    if len(costs) < 3:
        return _insufficient("double_ema")

    values = [c[1] for c in costs]
    level = values[0]
    trend = values[1] - values[0] if len(values) > 1 else 0

    for v in values:
        prev_level = level
        level = alpha * v + (1 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1 - beta) * trend

    last_date = costs[-1][0]
    forecast_dates = _generate_forecast_dates(last_date, forecast_days)

    predictions = []
    for i, fdate in enumerate(forecast_dates):
        pred = level + (i + 1) * trend
        ci = abs(level * 0.1 * (i + 1))
        predictions.append({
            "day_offset": i + 1,
            "date": fdate,
            "predicted_cost": round(max(0, pred), 6),
            "ci_lower": round(max(0, pred - ci), 6),
            "ci_upper": round(max(0, pred + ci), 6),
            "method": "double_ema",
        })
    return predictions


def predict_linear(db: Database, forecast_days: int = 7) -> list[dict]:
    """Linear regression forecast with 95% confidence bands."""
    costs = _get_daily_costs(db)
    if len(costs) < 3:
        return _insufficient("linear")

    values = [c[1] for c in costs]
    n = len(values)
    x_mean = (n - 1) / 2
    y_mean = mean(values)
    numerator = sum((i - x_mean) * (values[i] - y_mean) for i in range(n))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    slope = numerator / denominator if denominator != 0 else 0.0
    intercept = y_mean - slope * x_mean

    residuals = [values[i] - (intercept + slope * i) for i in range(n)]
    residual_std = stdev(residuals) if len(residuals) > 1 else 0.0

    last_date = costs[-1][0]
    forecast_dates = _generate_forecast_dates(last_date, forecast_days)

    predictions = []
    for i, fdate in enumerate(forecast_dates):
        x = n + i
        pred = intercept + slope * x
        ci = 1.96 * residual_std * (1 + 1 / n) ** 0.5
        predictions.append({
            "day_offset": i + 1,
            "date": fdate,
            "predicted_cost": round(max(0, pred), 6),
            "ci_lower": round(max(0, pred - ci), 6),
            "ci_upper": round(max(0, pred + ci), 6),
            "method": "linear",
        })
    return predictions


def predict_ensemble(db: Database, forecast_days: int = 7,
                     methods: list[str] | None = None) -> list[dict]:
    """Ensemble prediction averaging SMA(7), EMA(0.3), and Linear."""
    if methods is None:
        methods = ["sma", "ema", "linear"]

    method_funcs = {
        "sma": lambda: predict_sma(db, forecast_days=forecast_days),
        "ema": lambda: predict_ema(db, forecast_days=forecast_days),
        "double_ema": lambda: predict_double_ema(db, forecast_days=forecast_days),
        "linear": lambda: predict_linear(db, forecast_days=forecast_days),
    }

    all_predictions = {}
    valid_predictions = []

    for method in methods:
        func = method_funcs.get(method)
        if func is None:
            continue
        result = func()
        if result and result[0].get("method") != "insufficient":
            all_predictions[method] = result
            valid_predictions.append(result)

    if not valid_predictions:
        return _insufficient("ensemble")

    costs = _get_daily_costs(db)
    last_date = costs[-1][0] if costs else date.today().isoformat()
    forecast_dates = _generate_forecast_dates(last_date, forecast_days)

    ensemble = []
    for i in range(forecast_days):
        preds = [p[i]["predicted_cost"] for p in valid_predictions if i < len(p)]
        ci_lowers = [p[i].get("ci_lower", p[i]["predicted_cost"]) for p in valid_predictions if i < len(p)]
        ci_uppers = [p[i].get("ci_upper", p[i]["predicted_cost"]) for p in valid_predictions if i < len(p)]
        if not preds:
            continue
        individual = {m: all_predictions[m][i]["predicted_cost"]
                      for m in all_predictions if i < len(all_predictions[m])}
        ensemble.append({
            "day_offset": i + 1,
            "date": forecast_dates[i],
            "predicted_cost": round(mean(preds), 6),
            "ci_lower": round(max(0, mean(ci_lowers)), 6),
            "ci_upper": round(max(0, mean(ci_uppers)), 6),
            "method": "ensemble",
            "individual_predictions": individual,
        })
    return ensemble


def forecast(db: Database, days: int = 7, method: str = "ensemble") -> dict:
    """Convenience dispatcher for cost forecasting."""
    costs = _get_daily_costs(db)
    method_funcs = {
        "sma": predict_sma,
        "ema": predict_ema,
        "double_ema": predict_double_ema,
        "linear": predict_linear,
        "ensemble": predict_ensemble,
    }

    func: Any = method_funcs.get(method.lower())
    if func is None:
        return {
            "method": method,
            "forecast_days": days,
            "data_points_used": len(costs),
            "last_historical_date": costs[-1][0] if costs else None,
            "predictions": [],
            "error": f"Unknown method: {method}. Valid: {list(method_funcs.keys())}",
        }

    predictions = func(db, forecast_days=days) if method.lower() != "ensemble" else predict_ensemble(db, forecast_days=days)

    data_points = len(costs)
    return {
        "method": method,
        "forecast_days": days,
        "data_points_used": data_points,
        "last_historical_date": costs[-1][0] if costs else None,
        "predictions": predictions,
        "metadata": {
            "mape": None,  # requires actuals to compute
            "insufficient_data": data_points < 3,
        },
    }


def backtest_accuracy(db: Database, method: str = "sma", holdout_days: int = 7) -> dict:
    """Backtest prediction accuracy against historical holdout data."""
    costs = _get_daily_costs(db)
    if len(costs) < holdout_days + 5:
        return {"method": method, "mape": None, "rmse": None,
                "insufficient_data": True, "actual_vs_predicted": []}

    values = [c[1] for c in costs]
    train_values = values[:-holdout_days]
    actual_values = values[-holdout_days:]

    predictions = []
    if method == "sma":
        recent = train_values[-7:] if len(train_values) >= 7 else train_values
        predictions = [mean(recent)] * holdout_days
    elif method == "ema":
        level = mean(train_values[:min(7, len(train_values))])
        for v in train_values:
            level = 0.3 * v + 0.7 * level
        predictions = [level] * holdout_days
    elif method == "linear":
        n = len(train_values)
        x_mean = (n - 1) / 2
        y_mean = mean(train_values)
        num = sum((i - x_mean) * (train_values[i] - y_mean) for i in range(n))
        den = sum((i - x_mean) ** 2 for i in range(n))
        slope = num / den if den != 0 else 0
        intercept = y_mean - slope * x_mean
        predictions = [max(0, intercept + slope * (n + i)) for i in range(holdout_days)]
    else:
        return {"method": method, "mape": None, "rmse": None,
                "insufficient_data": False, "actual_vs_predicted": [],
                "error": f"Backtest not supported for method: {method}"}

    errors = [abs(actual_values[i] - predictions[i]) for i in range(holdout_days)]
    pct_errors = [
        e / a * 100 if a > 0 else 0.0
        for e, a in zip(errors, actual_values, strict=False)
    ]
    mape = round(mean(pct_errors), 2) if pct_errors else None
    rmse = round((sum(e ** 2 for e in errors) / holdout_days) ** 0.5, 6) if errors else None

    return {
        "method": method,
        "mape": mape,
        "rmse": rmse,
        "insufficient_data": False,
        "actual_vs_predicted": [
            {"actual": round(actual_values[i], 6), "predicted": round(predictions[i], 6),
             "abs_error": round(errors[i], 6), "pct_error": round(pct_errors[i], 2)}
            for i in range(holdout_days)
        ],
    }


def _insufficient(method: str) -> list[dict]:
    return [{
        "day_offset": 0,
        "date": "",
        "predicted_cost": 0.0,
        "ci_lower": 0.0,
        "ci_upper": 0.0,
        "method": "insufficient",
    }]
