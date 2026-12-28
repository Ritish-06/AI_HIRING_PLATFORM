# This file decides which question to ask next.
#
# For now it is a simple placeholder: it hands out ready-made questions.
# Later, the AI will take over. It will read the job and the candidate's earlier
# answers, and write the next question itself. Only this file will need to change.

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
    return make_question(job, 1)


def next_step(job, turns):
    # turns is the list of all questions asked so far.
    # The last one has just been answered by the candidate.
    question = make_question(job, len(turns) + 1)
    return {
        "score": None,  # Later: the AI will score the answer from 0 to 10
        "note": None,  # Later: the AI will explain the score in one sentence
        "action": "ask",  # Later: the AI can also decide to "finish" early
        "skill": question["skill"],
        "question": question["question"],
    }
