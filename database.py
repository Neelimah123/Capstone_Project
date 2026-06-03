import sqlite3

DB_NAME = "evaluation.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------- USERS ----------------
def create_users_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ---------------- QUESTIONS ----------------
def create_questions_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_text TEXT NOT NULL,
            model_answer_file TEXT NOT NULL,
            max_marks INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# ---------------- RESULTS ----------------
def create_results_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_username TEXT NOT NULL,
            question_id INTEGER NOT NULL,
            similarity REAL,
            marks REAL,
            feedback TEXT,
            sbert_score REAL,
            tfidf_score REAL,
            keyword_score REAL,
            length_score REAL,
            evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_username, question_id),
            FOREIGN KEY(question_id) REFERENCES questions(id),
            FOREIGN KEY(student_username) REFERENCES users(username)
        )
    """)

    conn.commit()
    conn.close()


# ---------------- CHECK USER ----------------
def check_user(username):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT password_hash, role FROM users WHERE username=?",
        (username,)
    )

    result = cursor.fetchone()
    conn.close()
    return result


# ---------------- INIT ----------------
def init_db():
    create_users_table()
    create_questions_table()
    create_results_table()
    print("✅ Database initialized successfully!")
