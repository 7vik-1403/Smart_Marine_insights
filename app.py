from flask import Flask, jsonify, render_template, request, session
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

from model import (
  
    run_anomaly_detection,
    run_feature_importance,
    run_forecast
)

app = Flask(__name__)
CORS(app)

app.secret_key = "super_secret_key"

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "@7vik123",
    "database": "marine_ai"
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin')
def admin_page():
    return render_template("admin.html")

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    username = data.get("username")
    password = data.get("password")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM admin_users WHERE username=%s", (username,))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    if user and check_password_hash(user["password"], password):
        session["admin"] = username
        return jsonify({"message": "Login successful"})

    return jsonify({"error": "Invalid credentials"}), 401


@app.route('/api/admin/logout')
def admin_logout():
    session.pop("admin", None)
    return jsonify({"message": "Logged out"})


def is_admin():
    return "admin" in session

# =========================
# ADMIN DATA INSERT
# =========================
@app.route('/api/admin/add-data', methods=['POST'])
def add_data():
    if not is_admin():
        return jsonify({"error": "Unauthorized"}), 403

    data = request.json

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO marine_data
        (dates, location, state, species, avg_daily_production,
         latitude, longitude, sea_surface_temperature, salinity, wind_speed, wave_height)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        data["dates"],
        data["location"],
        data["state"],
        data["species"],
        data["avg_daily_production"],
        data["latitude"],
        data["longitude"],
        data["sea_surface_temperature"],
        data["salinity"],
        data["wind_speed"],
        data["wave_height"]
    ))

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({"message": "Data added successfully"})

# =========================
# DATA APIs
# =========================
@app.route('/api/summary')
def summary():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            COUNT(*) AS total_records,
            COUNT(DISTINCT location) AS total_locations,
            COUNT(DISTINCT state) AS total_states,
            ROUND(AVG(avg_daily_production), 2) AS avg_production,
            ROUND(AVG(sea_surface_temperature), 2) AS avg_temp,
            ROUND(AVG(salinity), 2) AS avg_salinity,
            ROUND(AVG(wind_speed), 2) AS avg_wind,
            ROUND(AVG(wave_height), 2) AS avg_wave
        FROM marine_data
    """)

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return jsonify(result)


@app.route('/api/production-by-state')
def production_by_state():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            state,
            ROUND(AVG(avg_daily_production), 2) AS avg_prod,
            ROUND(AVG(sea_surface_temperature), 2) AS avg_temp,
            COUNT(*) AS count
        FROM marine_data
        GROUP BY state
        ORDER BY avg_prod DESC
    """)

    result = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(result)


@app.route('/api/timeseries')
def timeseries():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            dates,
            ROUND(AVG(avg_daily_production), 2) AS avg_prod,
            ROUND(AVG(sea_surface_temperature), 2) AS avg_temp,
            ROUND(AVG(salinity), 2) AS avg_sal,
            ROUND(AVG(wind_speed), 2) AS avg_wind,
            ROUND(AVG(wave_height), 2) AS avg_wave
        FROM marine_data
        GROUP BY dates
        ORDER BY dates
    """)

    result = cursor.fetchall()

    for row in result:
        row['dates'] = str(row['dates'])

    cursor.close()
    conn.close()

    return jsonify(result)


@app.route('/api/locations')
def locations():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            location,
            state,
            MAX(latitude) AS lat,
            MAX(longitude) AS lng,
            MAX(species) AS species,
            ROUND(AVG(avg_daily_production), 2) AS avg_prod,
            ROUND(AVG(sea_surface_temperature), 2) AS avg_temp,
            ROUND(AVG(salinity), 2) AS avg_sal,
            ROUND(AVG(wind_speed), 2) AS avg_wind,
            ROUND(AVG(wave_height), 2) AS avg_wave,
            COUNT(*) AS count
        FROM marine_data
        GROUP BY location, state
        ORDER BY avg_prod DESC
    """)

    result = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(result)


@app.route('/api/correlation')
def correlation():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            ROUND(sea_surface_temperature, 1) AS temp_bucket,
            ROUND(AVG(avg_daily_production), 2) AS avg_prod,
            COUNT(*) AS count
        FROM marine_data
        GROUP BY temp_bucket
        ORDER BY temp_bucket
    """)

    result = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(result)



@app.route('/api/ai/anomalies')
def ai_anomalies():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT dates, location, sea_surface_temperature,
               salinity, wind_speed, wave_height, avg_daily_production
        FROM marine_data
    """) 

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(run_anomaly_detection(rows))


@app.route('/api/ai/feature-importance')
def ai_feature_importance():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT sea_surface_temperature, salinity,
               wind_speed, wave_height, avg_daily_production
        FROM marine_data
    """)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(run_feature_importance(rows))


@app.route('/api/ai/forecast')
def ai_forecast():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            dates,
            ROUND(AVG(avg_daily_production), 2) AS avg_prod
        FROM marine_data
        GROUP BY dates
        ORDER BY dates
    """)

    rows = cursor.fetchall()

    for r in rows:
        r['dates'] = str(r['dates'])

    cursor.close()
    conn.close()

    return jsonify(run_forecast(rows))

if __name__ == '__main__':
    app.run(debug=True, port=5000)