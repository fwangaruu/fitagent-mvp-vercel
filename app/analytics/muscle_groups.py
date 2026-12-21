"""Map exercise names to a primary muscle group.

The Hevy CSV/API workout payloads don't include muscle groups (the exercise-template
endpoint is Pro-only), so this is a keyword mapping on exercise names. Rules are checked
in order and the first match wins. Unrecognised exercises are reported as "Other".
"""
import re

MUSCLE_ORDER = ["Chest", "Back", "Shoulders", "Biceps", "Triceps", "Quads",
                "Hamstrings", "Glutes", "Calves", "Core"]

_RULES = [
    ("Back", r"chest.?supported|t.?bar"),
    ("Triceps", r"tricep|skull|push.?down|close.?grip (bench|press)|overhead (tricep )?extension|"
                r"french press|bench dip|\bdips?\b(?!.*chest)"),
    ("Shoulders", r"upright row|lateral raise|side raise|front raise|rear delt|reverse (pec )?fly|"
                  r"face pull|overhead press|shoulder press|military|arnold|push press|\bohp\b|"
                  r"delt"),
    ("Core", r"crunch|plank|sit.?up|ab wheel|russian twist|leg raise|knee raise|hanging|wood.?chop|"
             r"v.?up|dead bug|mountain climber|\bcore\b|pallof|\babs?\b"),
    ("Calves", r"calf|calves"),
    ("Hamstrings", r"leg curl|hamstring|romanian|\brdl\b|stiff.?leg|good morning|nordic"),
    ("Glutes", r"hip thrust|glute|kickback|abduction|bridge"),
    ("Quads", r"squat|leg press|leg extension|lunge|step.?up|\bhack\b|sissy"),
    ("Biceps", r"curl|bicep|preacher"),
    ("Back", r"\brow\b|rows\b|pull.?up|chin.?up|pull.?down|\blat\b|pullover|deadlift|"
             r"back extension|hyperextension|rack pull|shrug"),
    ("Chest", r"bench|chest|push.?up|\bfly\b|flye|\bpec\b|crossover|press|\bdips?\b"),
]
_COMPILED = [(muscle, re.compile(pattern, re.I)) for muscle, pattern in _RULES]


def muscle_for_exercise(title):
    name = title or ""
    for muscle, pattern in _COMPILED:
        if pattern.search(name):
            return muscle
    return "Other"


def muscle_set_counts(workout):
    """Count non-warm-up sets per muscle group for a single workout."""
    counts = {}
    for exercise in workout.get("exercises", []):
        sets = [s for s in exercise.get("sets", []) if s.get("type") != "warmup"]
        if not sets:
            continue
        muscle = muscle_for_exercise(exercise.get("title"))
        counts[muscle] = counts.get(muscle, 0) + len(sets)
    return counts
