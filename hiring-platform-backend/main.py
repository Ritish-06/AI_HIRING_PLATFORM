from pathlib import Path

from fastapi import FastAPI, Response, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import interviewer
from database import create_tables, get_connection, now

app = FastAPI(title="AI Integrated Hiring Platform")

create_tables()


def job_from_row(row):
    job = dict(row)
    # skills are saved as text like "Python,SQL", and sent back as a list
    job["skills"] = job["skills"].split(",")
    return job


@app.get("/jobs")
def list_jobs():
    connection = get_connection()
    rows = connection.execute("SELECT * FROM jobs ORDER BY id").fetchall()

    jobs = []
    for row in rows:
        job = job_from_row(row)
        count = connection.execute(
            "SELECT COUNT(*) FROM interviews WHERE job_id = ?", (job["id"],)
        ).fetchone()[0]
        job["interview_count"] = count
        jobs.append(job)

    connection.close()
    return jobs


class JobIn(BaseModel):
    title: str = Field(min_length=1)
    company: str = Field(min_length=1)
    description: str = Field(min_length=1)
    skills: list[str] = Field(min_length=1)
    num_questions: int = Field(default=5, ge=1, le=10)


@app.post("/jobs")
def create_job(job: JobIn, response: Response):
    connection = get_connection()
    pointer = connection.execute(
        """
        INSERT INTO jobs (title, company, description, skills, num_questions, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (job.title, job.company, job.description, ",".join(job.skills), job.num_questions, now()),
    )
    connection.commit()

    new_id = pointer.lastrowid
    connection.close()

    response.status_code = status.HTTP_201_CREATED
    return {"id": new_id, **job.model_dump()}


def find_job(connection, job_id):
    row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return None
    return job_from_row(row)


@app.get("/jobs/{job_id}")
def get_job(job_id: int, response: Response):
    connection = get_connection()
    job = find_job(connection, job_id)
    connection.close()

    if job is None:
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    return job


@app.put("/jobs/{job_id}")
def update_job(job_id: int, job: JobIn, response: Response):
    connection = get_connection()
    pointer = connection.execute(
        """
        UPDATE jobs
        SET title = ?, company = ?, description = ?, skills = ?, num_questions = ?
        WHERE id = ?
        """,
        (job.title, job.company, job.description, ",".join(job.skills), job.num_questions, job_id),
    )
    connection.commit()
    connection.close()

    if pointer.rowcount == 0:
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    return {"id": job_id, **job.model_dump()}


class InterviewStart(BaseModel):
    job_id: int
    candidate_name: str = Field(min_length=1)


@app.post("/interviews")
def start_interview(body: InterviewStart, response: Response):
    connection = get_connection()
    job = find_job(connection, body.job_id)

    if job is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    connection.close()
    first = interviewer.first_question(job)
    connection = get_connection()
    if find_job(connection, body.job_id) is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    pointer = connection.execute(
        "INSERT INTO interviews (job_id, candidate_name, status, created_at) VALUES (?, ?, 'in_progress', ?)",
        (job["id"], body.candidate_name, now()),
    )
    interview_id = pointer.lastrowid

    connection.execute(
        "INSERT INTO turns (interview_id, number, skill, question, created_at) VALUES (?, 1, ?, ?, ?)",
        (interview_id, first["skill"], first["question"], now()),
    )
    connection.commit()
    connection.close()

    response.status_code = status.HTTP_201_CREATED
    return {
        "interview_id": interview_id,
        "number": 1,
        "total": job["num_questions"],
        "skill": first["skill"],
        "question": first["question"],
    }


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=2000)


def get_turns(connection, interview_id):
    rows = connection.execute(
        "SELECT * FROM turns WHERE interview_id = ? ORDER BY number", (interview_id,)
    ).fetchall()
    return [dict(row) for row in rows]


@app.post("/interviews/{interview_id}/answer")
def answer_question(interview_id: int, body: AnswerIn, response: Response):
    connection = get_connection()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE id = ?", (interview_id,)
    ).fetchone()

    if interview is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Interview not found"}

    if interview["status"] == "completed":
        connection.close()
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"message": "This interview is already completed"}

    # Later: the answer will be checked for prompt injection here, before it is saved.

    job = find_job(connection, interview["job_id"])
    turns = get_turns(connection, interview_id)
    open_turn = turns[-1]  # the latest question, which has no answer yet
    open_turn["answer"] = body.answer

    is_final = len(turns) >= job["num_questions"]
    step = interviewer.next_step(job, turns, is_final=is_final)

    connection.execute(
        "UPDATE turns SET answer = ?, score = ?, note = ? WHERE id = ?",
        (body.answer, step["score"], step["note"], open_turn["id"]),
    )

    if step["action"] == "finish":
        connection.execute(
            "UPDATE interviews SET status = 'completed', finished_at = ? WHERE id = ?",
            (now(), interview_id),
        )
        connection.commit()
        connection.close()
        # Later: the AI will write the scorecard here. We will save it in
        # overall_score, recommendation and scorecard, and return it.
        return {"done": True, "scorecard": None}

    number = open_turn["number"] + 1
    connection.execute(
        "INSERT INTO turns (interview_id, number, skill, question, created_at) VALUES (?, ?, ?, ?, ?)",
        (interview_id, number, step["skill"], step["question"], now()),
    )
    connection.commit()
    connection.close()

    return {
        "done": False,
        "number": number,
        "total": job["num_questions"],
        "skill": step["skill"],
        "question": step["question"],
    }


@app.get("/interviews/{interview_id}")
def get_interview(interview_id: int, response: Response):
    connection = get_connection()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE id = ?", (interview_id,)
    ).fetchone()

    if interview is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Interview not found"}

    job = find_job(connection, interview["job_id"])
    turns = get_turns(connection, interview_id)
    connection.close()

    return {
        "id": interview["id"],
        "job": job,
        "candidate_name": interview["candidate_name"],
        "status": interview["status"],
        "overall_score": interview["overall_score"],
        "recommendation": interview["recommendation"],
        "scorecard": None,  # Later: the AI's scorecard will be returned here
        "turns": turns,
        "created_at": interview["created_at"],
        "finished_at": interview["finished_at"],
    }


@app.get("/jobs/{job_id}/interviews")
def list_job_interviews(job_id: int, response: Response):
    connection = get_connection()
    job = find_job(connection, job_id)

    if job is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    # Highest score first. Scores are empty for now, so the newest interview comes first.
    rows = connection.execute(
        """
        SELECT id, candidate_name, status, overall_score, recommendation, created_at
        FROM interviews
        WHERE job_id = ?
        ORDER BY overall_score DESC, id DESC
        """,
        (job_id,),
    ).fetchall()
    connection.close()

    return [dict(row) for row in rows]


@app.delete("/jobs/{job_id}")
def delete_job(job_id: int, response: Response):
    connection = get_connection()
    job = find_job(connection, job_id)

    if job is None:
        connection.close()
        response.status_code = status.HTTP_404_NOT_FOUND
        return {"message": "Job not found"}

    # Delete the related data first: the turns, then the interviews, and finally the job.
    connection.execute(
        "DELETE FROM turns WHERE interview_id IN (SELECT id FROM interviews WHERE job_id = ?)",
        (job_id,),
    )
    connection.execute("DELETE FROM interviews WHERE job_id = ?", (job_id,))
    connection.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    connection.commit()
    connection.close()

    return {"message": "Job deleted"}


# Serve the frontend from the same origin as the API so browser requests to
# paths such as /jobs do not need a separate server or CORS configuration.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "hiring-platform-frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
