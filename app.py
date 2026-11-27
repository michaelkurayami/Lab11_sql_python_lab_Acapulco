
import os
import sqlite3
import uuid

from flask import (
    Flask, request, redirect,
    url_for, render_template_string, flash
)

from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required,
    current_user, logout_user
)

from werkzeug.utils import secure_filename
from PIL import Image

app = Flask(__name__)

app.secret_key = "profile_management_secret_key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE = os.path.join(BASE_DIR, "profiles.db")

UPLOAD_FOLDER = os.path.join(
    BASE_DIR, "static", "uploads"
)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

def get_db():

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    return conn

def create_database():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            display_name TEXT NOT NULL,
            image_filename TEXT
        )
    """)

    conn.commit()
    conn.close()

    print("Database created successfully!")

def insert_sample_users():

    conn = get_db()
    cursor = conn.cursor()

    sample_users = [
        ("Anna Reyes",),
        ("Carlos Dela Cruz",),
        ("Mika Santos",)
    ]

    for user in sample_users:

        cursor.execute("""
            INSERT INTO users (display_name)
            SELECT ?
            WHERE NOT EXISTS (
                SELECT 1 FROM users
                WHERE display_name = ?
            )
        """, (user[0], user[0]))

    conn.commit()
    conn.close()

    print("Sample users added successfully!")

class User(UserMixin):

    def __init__(self, user_id, display_name, image_filename):

        self.id = user_id
        self.display_name = display_name
        self.image_filename = image_filename


@login_manager.user_loader
def load_user(user_id):

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM users
        WHERE id = ?
    """, (user_id,))

    user_data = cursor.fetchone()

    conn.close()

    if user_data:

        return User(
            user_data["id"],
            user_data["display_name"],
            user_data["image_filename"]
        )

    return None

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        user_id = request.form.get("user_id")

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM users
            WHERE id = ?
        """, (user_id,))

        user_data = cursor.fetchone()

        conn.close()

        if user_data:

            user = User(
                user_data["id"],
                user_data["display_name"],
                user_data["image_filename"]
            )

            login_user(user)

            return redirect(url_for("dashboard"))

        flash("User not found!")

    return render_template_string("""
        <h1>Profile Management System</h1>

        <h2>Login</h2>

        <form method="POST">

            <label>Enter User ID:</label>

            <input
                type="number"
                name="user_id"
                required
            >

            <button type="submit">Login</button>

        </form>

        {% for message in get_flashed_messages() %}
            <p style="color:red;">{{ message }}</p>
        {% endfor %}
    """)

def allowed_file(file):

    if not file or not file.filename:
        return False

    filename = secure_filename(file.filename)

    if "." not in filename:
        return False

    extension = filename.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        return False

    if file.mimetype not in ["image/jpeg", "image/png"]:
        return False

    try:

        file.stream.seek(0)

        image = Image.open(file.stream)

        if image.format not in ["JPEG", "PNG"]:
            return False

        image.verify()

        file.stream.seek(0)

        return True

    except Exception:

        return False

@app.route("/update_profile", methods=["POST"])
@login_required
def update_profile():

    display_name = request.form.get(
        "display_name", ""
    ).strip()

    image_file = request.files.get("profile_image")

    if not display_name:

        flash("Display name cannot be empty!")

        return redirect(url_for("dashboard"))

    image_filename = current_user.image_filename

    if image_file and image_file.filename:

        if not allowed_file(image_file):

            flash(
                "Invalid image! Use JPG, JPEG, or PNG."
            )

            return redirect(url_for("dashboard"))

        safe_name = secure_filename(image_file.filename)

        unique_name = str(uuid.uuid4()) + "_" + safe_name

        image_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            unique_name
        )

        image_file.save(image_path)

        image_filename = unique_name

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET display_name = ?,
            image_filename = ?
        WHERE id = ?
    """, (
        display_name,
        image_filename,
        current_user.id
    ))

    conn.commit()
    conn.close()

    flash("Profile updated successfully!")

    return redirect(url_for("dashboard"))

@app.route("/")
@login_required
def dashboard():

    return render_template_string("""
        <h1>My Profile</h1>

        <h2>Welcome, {{ current_user.display_name }}!</h2>

        <p>User ID: {{ current_user.id }}</p>

        {% if current_user.image_filename %}

            <img
                src="{{ url_for(
                    'static',
                    filename='uploads/' + current_user.image_filename
                ) }}"
                width="180"
                height="180"
                style="object-fit:cover;"
            >

        {% else %}

            <p>No profile picture uploaded.</p>

        {% endif %}

        <hr>

        <h2>Update Profile</h2>

        <form
            method="POST"
            action="{{ url_for('update_profile') }}"
            enctype="multipart/form-data"
        >

            <label>Display Name:</label>

            <input
                type="text"
                name="display_name"
                value="{{ current_user.display_name }}"
                required
            >

            <br><br>

            <label>Upload Profile Picture:</label>

            <input
                type="file"
                name="profile_image"
                accept=".jpg,.jpeg,.png"
            >

            <br><br>

            <button type="submit">
                Update Profile
            </button>

        </form>

        {% for message in get_flashed_messages() %}

            <p style="color:green;">
                {{ message }}
            </p>

        {% endfor %}

        <br>

        <a href="{{ url_for('logout') }}">Logout</a>

    """)

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect(url_for("login"))

@app.errorhandler(413)
def file_too_large(error):

    return "Image is too large! Maximum size is 5 MB.", 413

if __name__ == "__main__":

    create_database()

    insert_sample_users()

    print("Starting Profile Management System...")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )
