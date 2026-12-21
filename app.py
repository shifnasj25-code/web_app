import os
from datetime import date

import psycopg2
from flask import Flask, jsonify, redirect, render_template, request, url_for
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

LOCATION = "Chennai, India"


def get_conn():
    # Set DATABASE_URL in Render > Environment (use the Internal URL there).
    return psycopg2.connect(os.environ["DATABASE_URL"], connect_timeout=10)


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def fetch_rows(start=None, end=None):
    """Return one row per date, newest insert wins if duplicates exist."""
    sql = """
        SELECT DISTINCT ON (date)
               date, temp_avg, temp_max, temp_min,
               humidity_pct, precipitation_mm, wind_speed
        FROM weather_data
    """
    clauses, args = [], []
    if start:
        clauses.append("date >= %s")
        args.append(start)
    if end:
        clauses.append("date <= %s")
        args.append(end)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY date, id DESC"

    with get_conn() as con, con.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def date_bounds():
    with get_conn() as con, con.cursor() as cur:
        cur.execute("SELECT MIN(date), MAX(date) FROM weather_data")
        return cur.fetchone()


def _values(rows, key):
    return [r[key] for r in rows if r[key] is not None]


def summarize(rows):
    temps = _values(rows, "temp_avg")
    highs = _values(rows, "temp_max")
    lows = _values(rows, "temp_min")
    humidity = _values(rows, "humidity_pct")
    rain = _values(rows, "precipitation_mm")
    wind = _values(rows, "wind_speed")

    def avg(values):
        return sum(values) / len(values) if values else None

    return {
        "days": len(rows),
        "temp_avg": avg(temps),
        "temp_max": max(highs) if highs else None,
        "temp_min": min(lows) if lows else None,
        "humidity_avg": avg(humidity),
        "rain_total": sum(rain) if rain else None,
        "rain_days": sum(1 for v in rain if v >= 1),
        "wind_avg": avg(wind),
    }


@app.template_filter("num")
def num(value, digits=1):
    return "–" if value is None else f"{value:.{digits}f}"


@app.route("/")
def home():
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
def dashboard():
    start = parse_date(request.args.get("start"))
    end = parse_date(request.args.get("end"))

    error = None
    rows, bounds = [], (None, None)
    try:
        bounds = date_bounds()
        rows = fetch_rows(start, end)
    except Exception as exc:  # show a readable message instead of a 500 page
        app.logger.exception("Database error")
        error = f"Could not read weather_data: {exc.__class__.__name__}"

    for r in rows:
        r["label"] = r["date"].strftime("%d %b %Y")
        r["weekday"] = r["date"].strftime("%a")

    chart = {
        "labels": [r["date"].strftime("%d %b") for r in rows],
        "avg": [r["temp_avg"] for r in rows],
        "max": [r["temp_max"] for r in rows],
        "min": [r["temp_min"] for r in rows],
        "rain": [r["precipitation_mm"] for r in rows],
    }

    return render_template(
        "index.html",
        rows=rows,
        stats=summarize(rows),
        chart=chart,
        location=LOCATION,
        start=start.isoformat() if start else "",
        end=end.isoformat() if end else "",
        min_date=bounds[0].isoformat() if bounds[0] else "",
        max_date=bounds[1].isoformat() if bounds[1] else "",
        error=error,
    )


@app.route("/api/weather")
def api_weather():
    start = parse_date(request.args.get("start"))
    end = parse_date(request.args.get("end"))
    rows = fetch_rows(start, end)
    for r in rows:
        r["date"] = r["date"].isoformat()
    return jsonify(rows)


if __name__ == "__main__":
    app.run(debug=True)