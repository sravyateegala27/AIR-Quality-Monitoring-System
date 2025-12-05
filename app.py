from flask import Flask, render_template, jsonify, request
import requests
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)

# -------------------------------
# Database setup
# -------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "aqi_data.db")

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS aqi_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            city TEXT,
            lat REAL,
            lon REAL,
            aqi INTEGER
        )
    """)
    conn.commit()
    conn.close()

init_db()

def init_user_settings():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notify_enabled INTEGER DEFAULT 1,
            threshold INTEGER DEFAULT 150,
            auto_refresh INTEGER DEFAULT 1
        )
    """)
    # Ensure one default settings record
    cursor.execute("SELECT COUNT(*) FROM user_settings")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO user_settings (notify_enabled, threshold, auto_refresh) VALUES (1, 150, 1)")
    conn.commit()
    conn.close()

# Call it during startup
init_user_settings()


# -------------------------------
# IQAir API Configuration
# -------------------------------
API_KEY = "ef084c1a-6f67-4721-8c2f-674e2f2f2a5d"
CITY_URL = "http://api.airvisual.com/v2/city"
NEAREST_URL = "http://api.airvisual.com/v2/nearest_city"

# -------------------------------
# Routes (Multiple Pages)
# -------------------------------
@app.route("/")
def home():
    return render_template("home.html")

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")

@app.route("/research")
def research():
    return render_template("research.html")

@app.route("/profile")
def profile():
    return render_template("profile.html")

@app.route("/settings")
def settings():
    return render_template("settings.html")

# -------------------------------
# API: Fetch AQI by city or lat/lon
# -------------------------------
@app.route("/api/aqi")
def api_aqi():
    city = request.args.get("city")
    lat = request.args.get("lat")
    lon = request.args.get("lon")

    try:
        if city:
            # Fetch AQI by city name
            response = requests.get(
                "http://api.airvisual.com/v2/city",
                params={"city": city, "state": "Telangana", "country": "India", "key": API_KEY}
            )
        elif lat and lon:
            # Fetch AQI by coordinates
            response = requests.get(
                NEAREST_URL, params={"lat": lat, "lon": lon, "key": API_KEY}
            )
        else:
            return jsonify({"error": "Missing parameters"}), 400

        data = response.json()
        if "data" not in data or "current" not in data["data"]:
            return jsonify({"error": "Invalid data from API"}), 500

        city_name = data["data"].get("city", "Unknown")
        aqi = data["data"]["current"]["pollution"]["aqius"]
        coords = data["data"]["location"]["coordinates"]
        lon_val = coords[0]
        lat_val = coords[1]

        # Save into SQLite
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO aqi_log (timestamp, city, lat, lon, aqi)
            VALUES (?, ?, ?, ?, ?)
        """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), city_name, lat_val, lon_val, aqi))
        conn.commit()
        conn.close()

        return jsonify({"city": city_name, "lat": lat_val, "lon": lon_val, "aqi": aqi})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# -------------------------------
# API: Get last 24 hours AQI history
# -------------------------------
@app.route("/api/history")
def api_history():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT timestamp, aqi FROM aqi_log ORDER BY timestamp DESC LIMIT 1440")
    rows = cursor.fetchall()
    conn.close()

    rows = rows[::-1]
    return jsonify([{"timestamp": r[0], "aqi": r[1]} for r in rows])

# -------------------------------
# Profile: Show saved AQI preferences and locations
# -------------------------------
@app.route("/api/profile_data")
def api_profile_data():
    """Return distinct locations and last AQI for profile view"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT city, lat, lon, aqi, MAX(timestamp)
        FROM aqi_log
        GROUP BY city
        ORDER BY MAX(timestamp) DESC
        LIMIT 20
    """)
    rows = cursor.fetchall()
    conn.close()

    data = [
        {
            "city": r[0],
            "lat": r[1],
            "lon": r[2],
            "aqi": r[3],
            "timestamp": r[4]
        }
        for r in rows
    ]
    return jsonify(data)

# -------------------------------
# API: User Notification Settings
# -------------------------------
@app.route("/api/settings", methods=["GET"])
def get_settings():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT notify_enabled, threshold, auto_refresh FROM user_settings LIMIT 1")
    row = cursor.fetchone()
    conn.close()

    return jsonify({
        "notify_enabled": bool(row[0]),
        "threshold": row[1],
        "auto_refresh": bool(row[2])
    })

@app.route("/api/settings", methods=["POST"])
def update_settings():
    data = request.json
    notify_enabled = 1 if data.get("notify_enabled") else 0
    threshold = int(data.get("threshold", 150))
    auto_refresh = 1 if data.get("auto_refresh") else 0

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE user_settings SET notify_enabled=?, threshold=?, auto_refresh=? WHERE id=1",
                   (notify_enabled, threshold, auto_refresh))
    conn.commit()
    conn.close()

    return jsonify({"message": "Settings updated successfully"})


# -------------------------------
# Chatbot Endpoint
# -------------------------------
@app.route("/chat", methods=["POST"])
def chat():
    """Simple chatbot logic for air quality advice"""
    user_message = request.json.get("message", "").lower()

    response = "I'm not sure I understand. Could you please clarify?"

    if "hello" in user_message or "hi" in user_message:
        response = "Hello! 😊 I can help you with air quality info and health tips."
    elif "aqi" in user_message:
        response = "AQI means Air Quality Index — under 50 is good, over 150 is unhealthy."
    elif "mask" in user_message:
        response = "If AQI is above 150, wearing an N95 mask outdoors is recommended."
    elif "exercise" in user_message:
        response = "Avoid outdoor exercise when AQI exceeds 100. Try indoor workouts!"
    elif "tips" in user_message or "advice" in user_message:
        response = "Keep windows closed, use an air purifier, and check AQI before going out."
    elif "thank" in user_message:
        response = "You're welcome! Stay safe and breathe clean air 🌱"

    return jsonify({"response": response})


# -------------------------------
# Run App
# -------------------------------
if __name__ == "__main__":
    app.run(debug=True)
