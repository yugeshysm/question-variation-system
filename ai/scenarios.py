"""Use structured scenario data for introductory concept comparisons."""
import json
import re

from ai.ollama_client import ask_ollama
from ai.similarity_checker import calculate_similarity


def scenario_kind(seed):
    s = ' '.join(seed.lower().split())
    for kind, pattern in (
        ('order', r'(?:explain the difference between|compare) (?:a )?stack and (?:a )?queue(?: with (?:real.world )?examples)?'),
        ('data', r'(?:explain|describe) database normalization and (?:its role in|how it helps in) reducing data redundancy(?: with (?:a suitable |an )?example)?'),
        ('learning', r'(?:explain the difference between|compare) supervised and unsupervised learning(?: with (?:suitable )?(?:applications|examples))?'),
        ('transport', r'compare tcp and udp in terms of reliability, speed, and (?:real.world )?applications'),
    ):
        if re.fullmatch(pattern+r'[.?]?', s):
            return kind


FIELDS = {
    'order': ('setting', 'item'),
    'data': ('parent', 'child'),
    'learning': ('setting',),
    'transport': ('setting',),
}
HINTS = {
    'order': 'Use a workplace setting and plural item names for pending requests or tasks that can be processed in different orders.',
    'data': 'Use singular English nouns for two tables. Each child refers to exactly one parent and a parent may have many children, e.g. customer and order. The parent has a name.',
    'learning': 'Give short names of distinct consumer products or services people review. Examples include laptops and food delivery.',
    'transport': 'Use plain English activity names like online tutoring or multiplayer gaming. No abbreviations. Each setting supports file downloads and live voice chat.',
}


def pair(kind, row, index):
    if kind == 'order':
        setting, item = row
        x,y,z = [chr(65 + (index*3+k)%26) for k in range(3)]
        setting = setting.capitalize()
        if index == 1:
            return (f'{setting}: three {item} arrive in order {x}, {y}, {z}. Which would a stack remove first, and which would a queue remove first? Explain the difference.',
                    f'A stack removes {z}, the newest item, under LIFO. A queue removes {x}, the oldest item, under FIFO.')
        if index == 2:
            return (f'{setting}: two {item} arrive, {x} then {y}. One is removed before {z} arrives. Compare the contents of a stack and queue in next-removal order after these events.',
                    f'The stack pops {y} first and then holds {z}, {x} in LIFO order. The queue removes {x} first and then holds {y}, {z} in FIFO order.')
        return (f'{setting}: three {item} arrive in order {x}, {y}, {z}. Compare a stack with a queue. In what order would each remove all three after the arrivals?',
                f'A stack uses LIFO (last in, first out), so it removes {z}, {y}, {x}. A queue uses FIFO (first in, first out), so it removes {x}, {y}, {z}.')
    if kind == 'data':
        parent,child=row
        if index == 1:
            return (f'A {parent} name is copied into 40 different {child} records for the same {parent} ID. Explain how database normalization reduces redundancy when the name changes.',
                    f'Without normalization, 40 copies must change together. Store the name once in a {parent} table keyed by ID. Reference it from each {child} through a foreign key. Only one name needs updating.')
        if index == 2:
            return (f'Two {child} records contain conflicting names for the same {parent} ID. Each ID has one current name. How can database normalization prevent this redundancy?',
                    f'Store exactly one current name per {parent} ID in a separate table with that ID as its primary key. Each {child} references it by foreign key. Joining on the ID retrieves the same name for both records.')
        return (f'Each {child} record stores the ID and name of its associated {parent}. Many records can refer to the same {parent}. Explain how database normalization reduces redundancy if the ID determines the name.',
                f'Store each {parent} name once in a {parent} table keyed by its ID. The {child} table keeps that ID as a foreign key. A name change then requires one update instead of repeated edits.')
    if kind == 'learning':
        records = f"customer reviews about {row[0]}"
        label = ["sentiment", "complaint type", "rating"][index % 3]
        if index == 1:
            return (f'You have {records} without labels. Compare unsupervised grouping with supervised prediction of the category “{label}”. What extra data would you need?',
                    f'Unsupervised clustering groups records by similar features without target labels. Supervised learning needs examples labeled with the correct “{label}” category to learn a predictor.')
        if index == 2:
            return (f'A team clusters {records} and assumes the clusters correspond to known “{label}” categories. Compare this unsupervised approach with supervised classification.',
                    f'Unsupervised clusters reflect feature similarity and may cross category boundaries. Supervised classification learns from labeled examples of “{label}” and can be evaluated on held-out labeled records.')
        return (f'Compare supervised and unsupervised learning for {records}. How would predicting the label “{label}” differ from discovering groups?',
                f'Supervised classification uses labeled examples to predict “{label}” for new records. Unsupervised clustering groups records by feature similarity without those labels. The clusters need not match the target categories.')
    row = (row[0].capitalize(),)
    if index%3 == 1:
        return (f'{row[0]}: a voice packet is lost during a call. Compare the latency and reliability trade-offs of TCP and UDP here and for downloading a document.',
                'TCP retransmits missing data and delivers bytes in order, useful for a complete document but potentially delaying audio. UDP can let later voice packets arrive without waiting for lost ones. The application must handle missing or reordered packets.')
    if index%3 == 2:
        return (f'{row[0]}: a designer says UDP is always faster than TCP. Evaluate that claim for a live audio channel and a software update, considering reliability.',
                'UDP has lower transport overhead but no guaranteed speed, delivery or ordering. It can suit live audio that tolerates losses. TCP supplies reliable ordered delivery for an update, though recovery from packet loss can add delay.')
    return (f'{row[0]}: compare TCP and UDP for a file download and live voice chat. Discuss reliability and latency.',
            'TCP provides an ordered, reliable byte stream for files. Retransmissions can delay later data. UDP offers lower protocol overhead without guaranteed delivery or ordering. Voice chat can discard late packets instead of waiting for retransmission. Neither guarantees lower latency.')


def scenarios(kind, seed, n, analysis):
    names = FIELDS[kind]
    schema = {'type':'object','required':['cases'],'properties':{'cases':{
        'type':'array','minItems':n,'maxItems':n,'items':{
            'type':'object','required':list(names),'additionalProperties':False,
            'properties':{key:{'type':'string'} for key in names}}}}}
    prompt = (f'Write {n} distinct realistic exam scenarios as short English noun phrases, one to four words per field. '
              'Use different industries. No punctuation. '+HINTS[kind])
    for _ in range(2):
        raw = ask_ollama(prompt, json_mode=schema, temperature=0.6)
        try:
            rows = [tuple(r[name].strip() for name in names) for r in json.loads(raw)['cases']]
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        if len(rows)!=n or len({row[0].lower() for row in rows})!=n:
            continue
        if any(not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9 -]{0,48}', v) for row in rows for v in row):
            continue
        if any(len(row)>1 and row[0].lower()==row[1].lower() for row in rows):
            continue
        items=[]
        for i,row in enumerate(rows):
            q,key=pair(kind,row,i)
            items.append(dict(variation_id=i+1, question=q, answer_key=key,
                              changed_aspect='Application: '+row[0], learning_objective=seed,
                              difficulty=analysis['difficulty'], cognitive_operation=analysis['question_type'],
                              similarity_score=calculate_similarity(seed,q)))
        return items
    return []
