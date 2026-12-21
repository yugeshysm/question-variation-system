"""Preserve multi-part learning objectives during drafting and filtering."""
import re

# Required patterns for each question and its key, plus focused drafting guidance.
RULES = [
    (r"stack.*queue|queue.*stack", "Comparison", "Data Structures",
     r"stack;queue", r"stack;queue;lifo|last.in;fifo|first.in",
     "Both structures in every question. Contrast LIFO stack and FIFO queue using concrete examples for both."),
    (r"supervised.*unsupervised", "Comparison", "Artificial Intelligence",
     r"\bsupervised;unsupervised", r"\bsupervised;unsupervised;label;cluster|group|pattern",
     "Each scenario must require BOTH supervised and unsupervised learning applications. Show labeled prediction and unlabeled clustering in each answer."),
    (r"deadlock", "Explanation", "Operating Systems",
     r"deadlock;four|4\b", r"mutual exclusion;hold.and.wait;no.preemption|non.preemption|no.pre.emption;circular.wait",
     "In every question ask to define deadlock and explain ALL FOUR necessary conditions in a different resource scenario. Each key must define deadlock and briefly explain mutual exclusion, hold and wait, no preemption, circular wait. Allow 90 words."),
    (r"tcp.*udp|udp.*tcp", "Comparison", "Computer Networks",
     r"tcp;udp", r"tcp;udp;reliab|deliver|retransmi;overhead|latency|delay|speed|faster",
     "Compare BOTH TCP and UDP for two applications in each item. Contrast TCP ordered reliable delivery and UDP lack of delivery guarantees. Explain UDP lower overhead without claiming guaranteed speed. Name applications for both."),
    (r"database normalization", "Explanation", "Database",
     r"normali[sz];redundan|duplicat|repeat", r"table|relation;key|_id|\bid\b;redundan|duplicat|repeat|once",
     "Show how database normalization reduces duplication. In each answer name two example tables and the foreign key that lets a shared fact be stored once. Atomic fields alone do not prevent duplication."),
]


def rule(seed):
    s = seed.lower()
    for pattern, op, topic, q, a, hint in RULES:
        if not re.search(pattern, s):
            continue
        if op == "Comparison" and not re.search(r"compar|differen|contrast|distinguish", s):
            continue
        if topic == "Operating Systems" and not re.search(r"(four|4) .*conditions", s):
            continue
        if topic == "Database" and not re.search(r"redundan|duplicat", s):
            continue
        return op, topic, q, a, hint


def covers(spec, question, answer):
    if not spec:
        return True
    return all(re.search(pattern, text, re.I)
               for tests, text in zip(spec[2:4], (question, answer))
               for pattern in tests.split(";"))
