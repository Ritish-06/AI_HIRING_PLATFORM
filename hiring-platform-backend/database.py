import sqlite3
from datetime import datetime

DB_FILE = "hiring.db"


def get_connection():
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row  # rows behave like dictionaries
    return connection


def now():
    return datetime.now().isoformat(timespec="seconds")


def create_tables():
    connection = get_connection()

    # One row per job posted by a recruiter.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL,
            skills TEXT NOT NULL,
            num_questions INTEGER NOT NULL,
            created_at TEXT
        )
        """
    )

    # One row per interview taken by a candidate. job_id points to jobs.id.
    # overall_score, recommendation and scorecard stay empty for now.
    # Later, the AI will fill them in when the interview ends.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            candidate_name TEXT NOT NULL,
            status TEXT NOT NULL,
            overall_score REAL,
            recommendation TEXT,
            scorecard TEXT,
            created_at TEXT,
            finished_at TEXT
        )
        """
    )

    # One row per question asked in an interview. interview_id points to interviews.id.
    # answer is empty until the candidate replies.
    # score and note stay empty for now. Later, the AI will fill them in.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            interview_id INTEGER NOT NULL,
            number INTEGER NOT NULL,
            skill TEXT,
            question TEXT NOT NULL,
            answer TEXT,
            score INTEGER,
            note TEXT,
            created_at TEXT
        )
        """
    )

    connection.commit()
    connection.close()
