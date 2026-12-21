import re

from ai.exercises import family
from ai.objectives import rule
from ai.geometry import rectangle_task


def analyze_question(question: str) -> dict:
    """
    Analyze a seed question and extract basic educational properties.
    """

    text = question.strip()
    lower_text = text.lower()

    def contains(term):
        return re.search(r"\b" + re.escape(term) + r"\b", lower_text) is not None


    # -----------------------------
    # 1. Detect question type
    # -----------------------------
    if any(contains(word) for word in [
        "explain", "describe", "discuss"
    ]):
        question_type = "Explanation"

    elif any(contains(word) for word in [
        "compare", "differentiate", "distinguish"
    ]):
        question_type = "Comparison"

    elif any(contains(word) for word in [
        "calculate", "compute", "find", "solve"
    ]):
        question_type = "Problem Solving"

    elif any(contains(word) for word in [
        "define", "what is", "what are"
    ]):
        question_type = "Definition"

    elif any(contains(word) for word in [
        "why", "reason"
    ]):
        question_type = "Reasoning"

    else:
        question_type = "General"

    # -----------------------------
    # 2. Estimate difficulty
    # -----------------------------
    if any(contains(word) for word in [
        "design", "evaluate", "analyze", "justify",
        "derive", "optimize"
    ]):
        difficulty = "Hard"

    elif any(contains(word) for word in [
        "explain", "compare", "differentiate",
        "describe", "calculate"
    ]):
        difficulty = "Medium"

    else:
        difficulty = "Easy"

    # -----------------------------
    # 3. Extract possible topic
    # -----------------------------
    topic = "General"

    topic_keywords = {
        "Algorithms": ["binary search", "linear search", "merge sort", "quicksort", "dijkstra"],
        "Mathematics": ["algebra", "equation", "quadratic", "derivative", "integral", "probability"],
        "Physics": ["velocity", "acceleration", "electric current", "kinetic energy", "momentum"],
        "Chemistry": ["stoichiometry", "molecule", "chemical reaction", "molar mass", "oxidation"],
        "Astronomy": ["solar system", "earth", "seasons", "planet", "orbit"],
        "Geography": ["continent", "climate", "latitude", "longitude", "river"],
        "History": ["revolution", "printing press", "reformation", "world war", "empire"],
        "Literature": ["metaphor", "poetry", "poem", "simile", "novel", "symbolism"],
        "Economics": ["market price", "supply and demand", "inflation", "opportunity cost", "price elasticity", "monetary policy"],
        "Grammar": ["pronoun", "adjective", "verb", "adverb", "passive voice"],
        "Computer Architecture": [
            "cpu", "cache", "processor", "memory",
            "register", "instruction"
        ],
        "Data Structures": [
            "array", "stack", "queue", "tree",
            "graph", "linked list"
        ],
        "Operating Systems": [
            "process", "thread", "deadlock",
            "scheduling", "memory management"
        ],
        "Database": [
            "database", "sql", "normalization",
            "transaction", "query"
        ],
        "Artificial Intelligence": [
            "machine learning", "artificial intelligence",
            "neural network", "classification",
            "clustering"
        ]
    }

    # Prefer specific phrases such as "memory management" over "memory".
    matches = [(len(term.split()), category) for category, terms in topic_keywords.items()
               for term in terms if contains(term)]
    if matches:
        topic = max(matches, key=lambda match: match[0])[1]

    # -----------------------------
    # 4. Extract key concepts
    # -----------------------------
    key_concepts = []

    for keyword in [
        "cpu",
        "cache",
        "memory",
        "processor",
        "stack",
        "queue",
        "tree",
        "graph",
        "database",
        "sql",
        "machine learning",
        "neural network"
    ]:
        if re.search(r"\b" + re.escape(keyword) + r"\b", lower_text):
            key_concepts.append(keyword)

    if topic == "Algorithms":
        key_concepts = [term for term in topic_keywords[topic] if contains(term)]

    spec = rule(text)
    if spec:
        question_type, topic = spec[:2]
    kind = family(text)
    if kind in ("python", "java"):
        topic, question_type = kind.title(), "Programming" if kind == "python" else "Explanation"
    if kind in ("profit", "work", "rectangle", "quadratic"):
        topic, question_type = ("Geometry" if kind == "rectangle" else "Mathematics"), "Problem Solving"
    geometry = rectangle_task(text)
    if geometry:
        topic = "Geometry"
        question_type = "Problem Solving"
        key_concepts = ["rectangle", geometry]

    return {
        "topic": topic,
        "question_type": question_type,
        "difficulty": difficulty,
        "key_concepts": key_concepts
    }
