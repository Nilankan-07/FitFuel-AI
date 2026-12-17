
from flask import (
    Flask, render_template, request,
    redirect, url_for, session, jsonify, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import date

app = Flask(__name__)
app.secret_key = "fitfuel-change-this-secret-key"

DATABASE = "fitfuel.db"


# =====================================
# 1. DATABASE CONNECTION
# =====================================

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


# =====================================
# 2. FOOD DATABASE
# Nutrition values are approximate per 100g
# =====================================

FOODS = [
    ("Boiled Egg", 155, 13, 1.1, 11),
    ("Chicken Breast", 165, 31, 0, 3.6),
    ("White Rice Cooked", 130, 2.7, 28, 0.3),
    ("Roti", 297, 9.8, 46, 7.5),
    ("Milk", 61, 3.2, 4.8, 3.3),
    ("Banana", 89, 1.1, 22.8, 0.3),
    ("Apple", 52, 0.3, 14, 0.2),
    ("Paneer", 265, 18.3, 1.2, 20.8),
    ("Oats", 389, 16.9, 66.3, 6.9),
    ("Peanut Butter", 588, 25, 20, 50),
    ("Almonds", 579, 21.2, 21.6, 49.9),
    ("Boiled Potato", 87, 1.9, 20.1, 0.1),
    ("Cooked Dal", 116, 9, 20, 0.4),
    ("Fish Curry", 120, 15, 4, 5),
    ("Chicken Curry", 180, 20, 5, 9),
    ("Mutton Curry", 250, 20, 3, 18),
    ("Curd", 98, 11, 3.4, 4.3),
    ("Bread", 265, 9, 49, 3.2),
    ("Orange", 47, 0.9, 11.8, 0.1),
    ("Sweet Potato", 86, 1.6, 20.1, 0.1),
    ("Cooked Chickpeas", 164, 8.9, 27.4, 2.6),
    ("Peanuts", 567, 25.8, 16.1, 49.2),
    ("Muri (Puffed Rice)", 402, 7.5, 90, 1),
    ("Idli", 146, 4.5, 29, 0.7),
    ("Dosa", 168, 4, 28, 4),
    ("Poha", 130, 2.5, 25, 2),
    ("Kochuri", 320, 7, 40, 15),
    ("Luchi", 330, 7, 48, 13),
    ("Samosa", 300, 6, 35, 15),
    ("Biryani", 180, 8, 22, 7)
]


# =====================================
# 3. CREATE DATABASE TABLES
# =====================================

def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            age INTEGER DEFAULT 19,
            height REAL DEFAULT 170,
            weight REAL DEFAULT 70,
            gender TEXT DEFAULT 'male',
            activity TEXT DEFAULT 'moderate',
            goal TEXT DEFAULT 'maintain'
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            calories REAL,
            protein REAL,
            carbs REAL,
            fat REAL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_id INTEGER NOT NULL,
            grams REAL NOT NULL,
            meal TEXT NOT NULL,
            log_date TEXT NOT NULL
        )
    """)

    for food in FOODS:
        db.execute("""
            INSERT OR IGNORE INTO foods
            (name, calories, protein, carbs, fat)
            VALUES (?, ?, ?, ?, ?)
        """, food)

    db.commit()
    db.close()


# =====================================
# 4. CALCULATE NUTRITION TARGETS
# =====================================

def calculate_targets(user):

    weight = user["weight"]
    height = user["height"]
    age = user["age"]

    if user["gender"] == "male":
        bmr = (10 * weight) + (6.25 * height) - (5 * age) + 5
    else:
        bmr = (10 * weight) + (6.25 * height) - (5 * age) - 161

    activity_levels = {
        "low": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "high": 1.725
    }

    tdee = bmr * activity_levels.get(
        user["activity"], 1.55
    )

    if user["goal"] == "lose":
        calories = tdee - 300
    elif user["goal"] == "gain":
        calories = tdee + 250
    else:
        calories = tdee

    return {
        "bmr": round(bmr),
        "tdee": round(tdee),
        "calories": round(calories),
        "protein": round((calories * 0.25) / 4),
        "carbs": round((calories * 0.45) / 4),
        "fat": round((calories * 0.30) / 9)
    }


# =====================================
# 5. HOME PAGE
# =====================================

@app.route("/")
def index():
    return render_template("index.html")


# =====================================
# 6. USER REGISTRATION
# =====================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        db = get_db()

        try:
            db.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

            db.commit()

        except sqlite3.IntegrityError:
            db.close()
            flash("This email is already registered.")
            return redirect(url_for("register"))

        db.close()

        flash("Account created successfully!")
        return redirect(url_for("login"))

    return render_template("register.html")


# =====================================
# 7. USER LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        db.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# =====================================
# 8. USER LOGOUT
# =====================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("index"))


# =====================================
# 9. USER PROFILE
# =====================================

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()

    if request.method == "POST":

        try:
            age = int(request.form.get("age"))
            height = float(request.form.get("height"))
            weight = float(request.form.get("weight"))

            gender = request.form.get("gender", "male")
            activity = request.form.get("activity", "moderate")
            goal = request.form.get("goal", "maintain")

            if not (13 <= age <= 100 and 100 <= height <= 250
                    and 25 <= weight <= 350):
                raise ValueError

            if gender not in ["male", "female"]:
                raise ValueError

            if activity not in ["low", "light", "moderate", "high"]:
                raise ValueError

            if goal not in ["lose", "gain", "maintain"]:
                raise ValueError

        except (TypeError, ValueError):
            db.close()
            flash("Please enter valid profile details.")
            return redirect(url_for("profile"))

        db.execute("""
            UPDATE users
            SET age = ?, height = ?, weight = ?,
                gender = ?, activity = ?, goal = ?
            WHERE id = ?
        """, (
            age, height, weight,
            gender, activity, goal,
            session["user_id"]
        ))

        db.commit()
        flash("Profile updated successfully!")

    user = db.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    db.close()

    return render_template("profile.html", user=user)


# =====================================
# 10. DASHBOARD
# =====================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()

    user = db.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    targets = calculate_targets(user)

    logs = db.execute("""
        SELECT logs.*, foods.name,
        foods.calories, foods.protein,
        foods.carbs, foods.fat
        FROM logs
        JOIN foods ON logs.food_id = foods.id
        WHERE logs.user_id = ? AND logs.log_date = ?
        ORDER BY logs.id DESC
    """, (
        session["user_id"],
        str(date.today())
    )).fetchall()

    totals = {
        "calories": 0,
        "protein": 0,
        "carbs": 0,
        "fat": 0
    }

    for item in logs:

        factor = item["grams"] / 100

        totals["calories"] += item["calories"] * factor
        totals["protein"] += item["protein"] * factor
        totals["carbs"] += item["carbs"] * factor
        totals["fat"] += item["fat"] * factor

    db.close()

    for key in totals:
        totals[key] = round(totals[key], 1)

    return render_template(
        "dashboard.html",
        user=user,
        targets=targets,
        totals=totals,
        logs=logs
    )


# =====================================
# 11. FOOD SEARCH API
# =====================================

@app.route("/api/foods")
def search_foods():

    query = request.args.get("q", "").strip()

    db = get_db()

    foods = db.execute("""
        SELECT * FROM foods
        WHERE name LIKE ?
        ORDER BY name
        LIMIT 50
    """, ("%" + query + "%",)).fetchall()

    db.close()

    return jsonify([
        dict(food) for food in foods
    ])


# =====================================
# 12. ADD FOOD TO DAILY LOG
# =====================================

@app.route("/api/add-food", methods=["POST"])
def add_food():

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    data = request.get_json(silent=True) or {}

    try:
        food_id = int(data["food_id"])
        grams = float(data["grams"])
        meal = str(data["meal"]).lower()

        if grams <= 0 or grams > 10000:
            raise ValueError

        if meal not in [
            "breakfast", "lunch", "snacks", "dinner"
        ]:
            raise ValueError

    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid food details"}), 400

    db = get_db()

    food = db.execute(
        "SELECT id FROM foods WHERE id = ?",
        (food_id,)
    ).fetchone()

    if not food:
        db.close()
        return jsonify({"error": "Food not found"}), 404

    db.execute("""
        INSERT INTO logs
        (user_id, food_id, grams, meal, log_date)
        VALUES (?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        food_id,
        grams,
        meal,
        str(date.today())
    ))

    db.commit()
    db.close()

    return jsonify({
        "message": "Food added successfully!"
    })


# =====================================
# 13. START APPLICATION
# =====================================

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
