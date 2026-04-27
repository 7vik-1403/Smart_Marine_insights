
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error


def rows_to_arrays(rows):
    X, y = [], []
    for r in rows:
        try:
            X.append([
                float(r['sea_surface_temperature']),
                float(r['salinity']),
                float(r['wind_speed']),
                float(r['wave_height'])
            ])
            y.append(float(r['avg_daily_production']))
        except (TypeError, ValueError):
            continue
    return np.array(X), np.array(y)


FEATURE_NAMES = [
    'Sea Surface Temp (°C)',
    'Salinity (PSU)',
    'Wind Speed (km/h)',
    'Wave Height (m)'
]


def run_anomaly_detection(rows):
    """
    Uses Isolation Forest to detect anomalous environmental
    conditions across all records.
    Returns list of anomalies with location, date, and reason.
    """
    X, _ = rows_to_arrays(rows)

    if len(X) < 10:
        return {"error": "Not enough data"}

    scaler = StandardScaler()
    X_sc   = scaler.fit_transform(X)

    iso = IsolationForest(contamination=0.07, random_state=42)
    labels = iso.fit_predict(X_sc)  

    anomalies   = []
    normal_count = 0

    for i, (row, label) in enumerate(zip(rows, labels)):
        if label == -1:
            temp  = float(row['sea_surface_temperature'])
            sal   = float(row['salinity'])
            wind  = float(row['wind_speed'])
            wave  = float(row['wave_height'])

            reasons = []
            if temp > 30 or temp < 25:  reasons.append(f"Abnormal temp ({temp}°C)")
            if sal  < 33.5:             reasons.append(f"Low salinity ({sal} PSU)")
            if wind > 25:               reasons.append(f"High wind ({wind} km/h)")
            if wave > 2.5:              reasons.append(f"High waves ({wave}m)")
            if not reasons:             reasons.append("Combined env anomaly")

            anomalies.append({
                "location":    row.get('location', 'Unknown'),
                "date":        str(row.get('dates', '')),
                "temperature": temp,
                "salinity":    sal,
                "wind_speed":  wind,
                "wave_height": wave,
                "reason":      "; ".join(reasons)
            })
        else:
            normal_count += 1

    return {
        "model":          "Isolation Forest (Anomaly Detection)",
        "total_records":  len(rows),
        "anomaly_count":  len(anomalies),
        "normal_count":   normal_count,
        "anomaly_rate":   round(len(anomalies) / len(rows) * 100, 1),
        "anomalies":      anomalies[:15]   
    }

def run_feature_importance(rows):
    """
    Trains a Random Forest Regressor and extracts
    feature importances — showing which environmental
    variable has the most influence on fish production.
    """
    X, y = rows_to_arrays(rows)

    if len(X) < 10:
        return {"error": "Not enough data"}

    scaler   = StandardScaler()
    X_sc     = scaler.fit_transform(X)

    rf = RandomForestRegressor(n_estimators=100, random_state=42)
    rf.fit(X_sc, y)

    importances = rf.feature_importances_
    ranked = sorted(
        zip(FEATURE_NAMES, importances),
        key=lambda x: x[1], reverse=True
    )

    features = [
        {
            "feature":    name,
            "importance": round(float(imp), 4),
            "pct":        round(float(imp) * 100, 1)
        }
        for name, imp in ranked
    ]

    top = features[0]

    return {
        "model":       "Random Forest — Feature Importance",
        "features":    features,
        "top_factor":  top["feature"],
        "top_pct":     top["pct"],
        "insight":     f"{top['feature']} is the strongest predictor of fish production, "
                       f"accounting for {top['pct']}% of model importance."
    }

def run_forecast(timeseries_rows):
    """
    Takes daily time-series records (sorted by date).
    Uses a weighted moving average + linear regression trend
    to forecast the next 7 days of production.
    """
    if len(timeseries_rows) < 7:
        return {"error": "Need at least 7 days of data"}

    values = [float(r['avg_prod']) for r in timeseries_rows]
    dates  = [str(r['dates']) for r in timeseries_rows]

    X_idx = np.arange(len(values)).reshape(-1, 1)
    y_val = np.array(values)

    trend_model = LinearRegression()
    trend_model.fit(X_idx, y_val)

    n = len(values)
    forecast_indices = np.arange(n, n + 7).reshape(-1, 1)
    forecast_values  = trend_model.predict(forecast_indices)

    forecast = []
    for i, val in enumerate(forecast_values):
        val = round(float(val), 2)
        forecast.append({
            "day":        f"Day +{i+1}",
            "predicted":  val,
            "lower":      round(val * 0.95, 2),
            "upper":      round(val * 1.05, 2)
        })

    historical = [
        {"date": d, "value": round(v, 2)}
        for d, v in zip(dates[-15:], values[-15:])
    ]

    slope     = round(float(trend_model.coef_[0]), 3)
    direction = "increasing 📈" if slope > 0 else "decreasing 📉"

    return {
        "model":      "Linear Trend Forecast",
        "historical": historical,
        "forecast":   forecast,
        "slope":      slope,
        "trend":      direction,
        "insight":    f"Production trend is {direction} by ~{abs(slope)} kg/day. "
                      f"Forecast for next 7 days ranges from "
                      f"{forecast[0]['predicted']} to {forecast[-1]['predicted']} kg/day."
    }
