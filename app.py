
import os
import logging
import psycopg2

from flask import Flask, render_template, request, jsonify
from datetime import datetime

app = Flask(__name__)

app.logger.setLevel(logging.INFO)


# ---------------------------------
# DATABASE CONNECTION
# ---------------------------------

def get_connection():

    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL is missing")

    return psycopg2.connect(
        database_url,
        sslmode="require"
    )


# ---------------------------------
# FETCH WEATHER DATA
# ---------------------------------

def fetch_rows(start_date=None, end_date=None):

    conn = get_connection()

    try:
        with conn.cursor() as cursor:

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

            query += " ORDER BY date DESC, id DESC"

            cursor.execute(query, values)

            rows = cursor.fetchall()

        return rows

    finally:
        conn.close()


# ---------------------------------
# WEATHER STATISTICS
# ---------------------------------

def summarize(rows):

    if not rows:
        return {
            "avg_temp": 0,
            "max_temp": 0,
            "min_temp": 0,
            "avg_humidity": 0,
            "total_rainfall": 0,
            "avg_wind": 0,
            "total_records": 0
        }

    avg_temps = [r[2] for r in rows if r[2] is not None]
    max_temps = [r[3] for r in rows if r[3] is not None]
    min_temps = [r[4] for r in rows if r[4] is not None]
    humidities = [r[5] for r in rows if r[5] is not None]
    rainfall = [r[6] for r in rows if r[6] is not None]
    winds = [r[7] for r in rows if r[7] is not None]

    return {
        "avg_temp": round(sum(avg_temps) / len(avg_temps), 2) if avg_temps else 0,

        "max_temp": round(max(max_temps), 2) if max_temps else 0,

        "min_temp": round(min(min_temps), 2) if min_temps else 0,

        "avg_humidity": round(sum(humidities) / len(humidities), 2) if humidities else 0,

        "total_rainfall": round(sum(rainfall), 2),

        "avg_wind": round(sum(winds) / len(winds), 2) if winds else 0,

        "total_records": len(rows)
    }


# ---------------------------------
# DASHBOARD
# ---------------------------------

@app.route("/")
@app.route("/dashboard")
def dashboard():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    try:

        if start_date:
            datetime.strptime(start_date, "%Y-%m-%d")

        if end_date:
            datetime.strptime(end_date, "%Y-%m-%d")

        if start_date and end_date and start_date > end_date:
            raise ValueError("Start date cannot be after end date")

        rows = fetch_rows(start_date, end_date)

        stats = summarize(rows)

        return render_template(
            "dashboard.html",
            location="Chennai",
            rows=rows,
            stats=stats,
            start_date=start_date or "",
            end_date=end_date or "",
            db_error=None
        )

    except Exception as e:

        app.logger.exception("Dashboard error")

        return render_template(
            "dashboard.html",
            location="Chennai",
            rows=[],
            stats=summarize([]),
            start_date=start_date or "",
            end_date=end_date or "",
            db_error=str(e)
        ), 500


# ---------------------------------
# WEATHER API
# ---------------------------------

@app.route("/api/weather")
def weather_api():

    try:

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

    except Exception:

        app.logger.exception("Weather API error")

        return jsonify({
            "error": "Unable to fetch weather data"
        }), 500


# ---------------------------------
# RUN APPLICATION
# ---------------------------------

if __name__ == "__main__":

    app.run(debug=True)
