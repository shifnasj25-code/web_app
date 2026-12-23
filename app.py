
import os
import psycopg2

from flask import Flask, render_template, request, jsonify

app = Flask(__name__)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_connection():

    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL environment variable is missing")

    return psycopg2.connect(database_url)


# --------------------------------------------------
# FETCH WEATHER DATA
# --------------------------------------------------

def fetch_rows(start_date=None, end_date=None):

    conn = get_connection()
    cursor = conn.cursor()

    query = """
        SELECT DISTINCT ON (date)
            id,
            date,
            temp_avg,
            temp_max,
            temp_min,
            humidity_pct,
            precipitation_mm,
            wind_speed
        FROM weather_data
    """

    conditions = []
    values = []

    if start_date:
        conditions.append("date >= %s")
        values.append(start_date)

    if end_date:
        conditions.append("date <= %s")
        values.append(end_date)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY date, id DESC"

    try:
        cursor.execute(query, values)
        rows = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    return rows


# --------------------------------------------------
# CALCULATE WEATHER STATISTICS
# --------------------------------------------------

def summarize(rows):

    if not rows:
        return {
            "avg_temp": 0,
            "max_temp": 0,
            "min_temp": 0,
            "avg_humidity": 0,
            "total_rainfall": 0,
            "avg_wind": 0
        }

    temperatures = [
        r[2] for r in rows if r[2] is not None
    ]

    max_temperatures = [
        r[3] for r in rows if r[3] is not None
    ]

    min_temperatures = [
        r[4] for r in rows if r[4] is not None
    ]

    humidities = [
        r[5] for r in rows if r[5] is not None
    ]

    rainfalls = [
        r[6] for r in rows if r[6] is not None
    ]

    wind_speeds = [
        r[7] for r in rows if r[7] is not None
    ]

    return {
        "avg_temp": round(
            sum(temperatures) / len(temperatures), 2
        ) if temperatures else 0,

        "max_temp": max(max_temperatures) if max_temperatures else 0,

        "min_temp": min(min_temperatures) if min_temperatures else 0,

        "avg_humidity": round(
            sum(humidities) / len(humidities), 2
        ) if humidities else 0,

        "total_rainfall": round(
            sum(rainfalls), 2
        ),

        "avg_wind": round(
            sum(wind_speeds) / len(wind_speeds), 2
        ) if wind_speeds else 0
    }


# --------------------------------------------------
# DASHBOARD ROUTE
# --------------------------------------------------

@app.route("/")
@app.route("/dashboard")
def dashboard():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    rows = fetch_rows(start_date, end_date)

    stats = summarize(rows)

    location = "Chennai"

    return render_template(
        "dashboard.html",
        location=location,
        rows=rows,
        stats=stats
    )


# --------------------------------------------------
# WEATHER API ROUTE
# --------------------------------------------------

@app.route("/api/weather")
def weather_api():

    rows = fetch_rows()

    data = []

    for row in rows:

        data.append({
            "id": row[0],
            "date": str(row[1]),
            "temp_avg": row[2],
            "temp_max": row[3],
            "temp_min": row[4],
            "humidity_pct": row[5],
            "precipitation_mm": row[6],
            "wind_speed": row[7]
        })

    return jsonify(data)


# --------------------------------------------------
# RUN FLASK APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(debug=True)
