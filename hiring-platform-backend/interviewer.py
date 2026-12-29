"""Create role-specific interview questions with a local template fallback."""

from llm_integration import generate_interview_question

QUESTION_TEMPLATES = [
    "Tell me about your experience with {skill}.",
    "Describe a problem you solved using {skill}.",
    "What do you find most difficult about {skill}?",
    "How would you explain {skill} to a beginner?",
    "Which mistakes do people often make when using {skill}?",
]


def make_question(job, number):
    skills = job["skills"]
    skill = skills[(number - 1) % len(skills)]
    template = QUESTION_TEMPLATES[(number - 1) % len(QUESTION_TEMPLATES)]
    return {"skill": skill, "question": template.format(skill=skill)}


def first_question(job):
    return generate_interview_question(job, []) or make_question(job, 1)


def next_step(job, turns, is_final=False):
    if is_final:
        return {
            "score": None,
            "note": None,
            "action": "finish",
            "skill": turns[-1]["skill"],
            "question": None,
        }

    generated = generate_interview_question(job, turns)
    if generated:
        return {
            "score": None,
            "note": None,
            "action": "ask",
            "skill": generated["skill"],
            "question": generated["question"],
        }

    # Keep interviews available when no API key is configured or Gemini is down.
    question = make_question(job, len(turns) + 1)
    return {
        "score": None,
        "note": None,
        "action": "ask",
        "skill": question["skill"],
        "question": question["question"],
    }
