import os
import sqlite3
import fitz
import re
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from evaluation import evaluate_answer
from database import check_user, get_connection, init_db

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

BASE_UPLOAD = "uploads"
MODEL_FOLDER = os.path.join(BASE_UPLOAD, "Model_answers")
STUDENT_FOLDER = os.path.join(BASE_UPLOAD, "Student_answers")

os.makedirs(MODEL_FOLDER, exist_ok=True)
os.makedirs(STUDENT_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(pdf_path):
    if not os.path.exists(pdf_path) or os.path.getsize(pdf_path) == 0:
        return None
    try:
        text = ""
        with fitz.open(pdf_path) as doc:
            for page in doc:
                # Normalize rotation to handle upside-down or sideways pages
                page.set_rotation(0)
                # Sort text to ensure left-to-right, top-to-bottom reading order
                text += page.get_text("text", sort=True) + " "
        return text.strip()
    except Exception:
        return None


# Initialize database
init_db()

@app.route("/")
def home():
    return redirect("/login")

# SIGNUP
@app.route("/signup", methods=["GET", "POST"])
def signup():
    message = None

    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        role = request.form["role"]

        if len(password) < 6:
            message = "❌ Password must be at least 6 characters long"
        elif not re.search(r"\d", password):
            message = "❌ Password must contain at least 1 digit"
        elif not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            message = "❌ Password must contain at least 1 special symbol"
        else:
            conn = get_connection()
            cursor = conn.cursor()

            try:
                hashed_password = generate_password_hash(password)
                cursor.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                    (username, hashed_password, role),
                )
                conn.commit()
                return redirect("/login")

            except sqlite3.IntegrityError:
                message = "❌ Username already exists"
            except Exception:
                message = "❌ Unable to create account right now"

            finally:
                conn.close()

    return render_template("signup.html", message=message)

# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    message = None

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        result = check_user(username)

        if result and check_password_hash(result[0], password):
            session["username"] = username
            session["role"] = result[1]
            return redirect("/faculty" if result[1] == "faculty" else "/student")
        else:
            message = "❌ Invalid credentials"

    return render_template("login.html", message=message)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# FACULTY DASHBOARD
@app.route("/faculty", methods=["GET", "POST"])
def faculty():
    if session.get("role") != "faculty":
        return redirect("/login")

    message = None

    if request.method == "POST":
        question_text = request.form["question_text"].strip()
        model_file = request.files["model_answer_file"]
        max_marks = request.form["max_marks"].strip()

        if not question_text:
            message = "❌ Question text is required"
        elif not max_marks.isdigit() or int(max_marks) <= 0:
            message = "❌ Max marks must be a positive number"
        elif not model_file or not allowed_file(model_file.filename):
            message = "❌ Upload PDF only"
        else:
            filename = secure_filename(model_file.filename)
            model_path = os.path.join(MODEL_FOLDER, filename)
            model_file.save(model_path)

            model_text = extract_text_from_pdf(model_path)
            if not model_text:
                if os.path.exists(model_path):
                    os.remove(model_path)
                message = "❌ Model answer PDF is empty or unreadable"
                return render_template("faculty.html", message=message)

            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                "INSERT INTO questions (question_text, model_answer_file, max_marks) VALUES (?, ?, ?)",
                (question_text, model_path, max_marks),
            )

            conn.commit()
            conn.close()
            message = "✅ Question added successfully"

    return render_template("faculty.html", message=message)

# FACULTY - LIST STUDENTS
@app.route("/faculty/results")
def faculty_results():
    if session.get("role") != "faculty":
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT DISTINCT student_username FROM results ORDER BY student_username"
    )
    students = cursor.fetchall()

    conn.close()
    return render_template("faculty_result.html", students=students)


# FACULTY - STUDENT DETAILS
@app.route("/faculty/results/<student>")
def faculty_student_results(student):
    if session.get("role") != "faculty":
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT q.question_text,
               q.max_marks,
               r.marks,
               r.feedback,
               r.sbert_score,
               r.tfidf_score,
               r.keyword_score
        FROM questions q
        LEFT JOIN results r
            ON q.id = r.question_id
            AND r.student_username = ?
        ORDER BY q.id
        """,
        (student,),
    )

    results = cursor.fetchall()
    conn.close()

    return render_template(
        "faculty_student_result.html",
        student=student,
        results=results,
    )

# FACULTY - ANALYTICS
@app.route("/faculty/analytics")
def faculty_analytics():
    if session.get("role") != "faculty":
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    # 1. Average marks per question
    cursor.execute("""
        SELECT q.question_text, IFNULL(AVG(r.marks), 0), q.max_marks
        FROM questions q
        LEFT JOIN results r ON q.id = r.question_id
        GROUP BY q.id
    """)
    avg_results = cursor.fetchall()
    
    # Create labels (truncated question text) and calculate average percentage per question
    question_labels = [f"Q: {row[0][:30]}..." if len(row[0]) > 30 else f"Q: {row[0]}" for row in avg_results]
    question_averages = [round((row[1] / row[2]) * 100, 2) if row[2] else 0 for row in avg_results]

    # 2. Student Leaderboard & Score Distribution
    cursor.execute("""
        SELECT r.student_username, SUM(r.marks) as total_marks, SUM(q.max_marks) as total_max
        FROM results r
        JOIN questions q ON r.question_id = q.id
        GROUP BY r.student_username
        ORDER BY (SUM(r.marks) / SUM(q.max_marks)) DESC
    """)
    student_results = cursor.fetchall()
    conn.close()

    leaderboard = []
    dist = {"high": 0, "mid": 0, "low": 0}

    for row in student_results:
        username, total_marks, total_max = row
        percentage = (total_marks / total_max) * 100 if total_max else 0
        leaderboard.append({"username": username, "score": round(total_marks, 2), "percentage": round(percentage, 2)})

        if percentage >= 80:
            dist["high"] += 1
        elif percentage >= 50:
            dist["mid"] += 1
        else:
            dist["low"] += 1

    return render_template(
        "faculty_analytics.html",
        question_labels=question_labels,
        question_averages=question_averages,
        leaderboard=leaderboard,
        dist=dist
    )

# STUDENT DASHBOARD
@app.route("/student")
def student():
    if session.get("role") != "student":
        return redirect("/login")
    return render_template("student.html", message=None)

# STUDENT UPLOAD
@app.route("/upload_answers", methods=["POST"])
def upload_answers():
    if session.get("role") != "student":
        return redirect("/login")

    uploaded_files = request.files.getlist("answer_folder")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, question_text, model_answer_file, max_marks FROM questions ORDER BY id")
    questions = cursor.fetchall()

    if not questions:
        conn.close()
        return render_template(
            "student.html",
            message="No questions are available yet. Please contact your faculty.",
        )

    file_map = {}
    for file in uploaded_files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_map[filename] = file

    student_dir = os.path.join(STUDENT_FOLDER, session["username"])
    os.makedirs(student_dir, exist_ok=True)

    valid_pdf_uploaded = any(
        file and allowed_file(file.filename)
        for file in uploaded_files
    )

    if not valid_pdf_uploaded:
        conn.close()
        return render_template(
            "student.html",
            message="Please upload at least one PDF answer file.",
        )

    for question_id, question_text, model_file, max_marks in questions:
        expected_filename = f"Q{question_id}.pdf"
        model_text = extract_text_from_pdf(model_file)

        if not model_text:
            cursor.execute(
                """
                INSERT OR REPLACE INTO results (
                    student_username,
                    question_id,
                    marks,
                    feedback,
                    sbert_score,
                    tfidf_score,
                    keyword_score,
                    length_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["username"],
                    question_id,
                    0,
                    "Model answer is unreadable. Faculty needs to re-upload it.",
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ),
            )
            continue

        if expected_filename not in file_map:
            cursor.execute(
                "INSERT OR REPLACE INTO results (student_username, question_id, marks, feedback, sbert_score, tfidf_score, keyword_score, length_score) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (session["username"], question_id, 0, "Not Attempted", 0.0, 0.0, 0.0, 0.0),
            )
            continue

        answer_file = file_map[expected_filename]
        student_path = os.path.join(student_dir, expected_filename)
        answer_file.save(student_path)

        student_text = extract_text_from_pdf(student_path)

        if not student_text:
            cursor.execute(
                """
                INSERT OR REPLACE INTO results (
                    student_username,
                    question_id,
                    marks,
                    feedback,
                    sbert_score,
                    tfidf_score,
                    keyword_score,
                    length_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session["username"],
                    question_id,
                    0,
                    "Answer PDF is empty or unreadable.",
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ),
            )
            continue

        marks, feedback, sbert_score, tfidf_score, kw_score, len_score = evaluate_answer(
            student_text,
            model_text,
            int(max_marks),
        )

        cursor.execute(
            "INSERT OR REPLACE INTO results (student_username, question_id, marks, feedback, sbert_score, tfidf_score, keyword_score, length_score) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (session["username"], question_id, marks, feedback, sbert_score, tfidf_score, kw_score, len_score),
        )

    conn.commit()
    conn.close()

    return redirect("/student/results")

# STUDENT RESULTS
@app.route("/student/results")
def student_results():
    if session.get("role") != "student":
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT q.question_text,
               r.marks,
               q.max_marks,
               r.feedback,
               r.sbert_score,
               r.tfidf_score,
               r.keyword_score,
               r.length_score
        FROM questions q
        LEFT JOIN results r
            ON q.id = r.question_id
            AND r.student_username = ?
        ORDER BY q.id
        """,
        (session["username"],),
    )

    rows = cursor.fetchall()
    conn.close()

    return render_template("student_results.html", results=rows)

if __name__ == "__main__":
    app.run(debug=True)

    
