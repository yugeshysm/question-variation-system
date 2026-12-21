"""Construct keys from known inputs for narrowly supported exercise families."""
import re
from random import SystemRandom
from fractions import Fraction

from ai.geometry import dimensions
from ai.similarity_checker import calculate_similarity

rng = SystemRandom()


def family(seed):
    s = ' '.join(seed.lower().split())
    if re.search(r'\b(?:also|then|justify|prove|derive|graph|convert|explain why|round|nearest|additional|discount|loss|ratio|twice|half|percent increase)\b',s):
        return None
    nums = re.findall(r'\d+', s)
    if re.fullmatch(r"(?:solve )?(?:the )?quadratic equation x(?:²|\^2)\s*[+-]\s*\d*x\s*[+-]\s*\d+\s*=\s*0 (?:using|by) (?:the )?factori[sz]ation(?: method)?[.?]?", s):
        return 'quadratic'
    if re.fullmatch(r"what is (?:a )?deadlock in an operating system\? explain the four necessary conditions for deadlock[.?]?",s):
        return 'deadlock'
    if dimensions(s) and re.search(r'(?:area and perimeter|perimeter and area)[.?]?$', s) and 'rectangular' in s and re.search(r'(area and perimeter|perimeter and area)', s) and not re.search(r'diagonal|cost|border|ratio|shaded|convert|increase|decrease|excluding|remaining|prism|scale|volume',s):
        return 'rectangle'
    if len(nums)==2 and re.search(r'purchases|buys|bought',s) and '₹' in s and re.search(r'sells|sold',s) and 'profit percentage' in s and not re.search('tax|discount|expense|commission|repair|overhead',s):
        return 'profit'
    if len(nums)==2 and s.count('days')>=2 and 'together' in s and re.search(r'\b(?:complete|do|finish)\b', s) and re.search('same (task|work|job)',s) and not re.search('leave|after|alternate|before|partway',s):
        return 'work'
    if re.fullmatch(r'write a python (program|function) to find the second (largest|highest) distinct (element|number|value) in a list without using (the )?(built-in )?sort( function)?[.?]?',s):
        return 'python'
    if re.fullmatch(r'(explain|compare) (method )?overloading and (method )?overriding in java with (suitable )?code examples?[.?]?',s):
        return 'java'


def term(x, suffix=''):
    return (' + ' if x>0 else ' - ') + str(abs(x)) + suffix


def exercise(kind, i):
    j=i%3
    if kind=='quadratic':
        a,b=rng.sample(range(1,16),2)
        if j==1: a=-a
        if j==2: a,b=-a,-b
        equation='x²'+term(-a-b,'x')+term(a*b)+' = 0'
        q=['Factor and solve ', 'Find both roots by factoring ', 'Use factorization to solve '][j]+equation+'.'
        return q, f'(x{term(-a)})(x{term(-b)}) = 0, so x = {a} or x = {b}.', 'Roots and coefficients'
    if kind=='rectangle':
        a,b=sorted(rng.sample(range(4,60),2),reverse=True)
        q=[f'A rectangular playground measures {a} m by {b} m. Find its area and perimeter.',
           f'Find the perimeter and area of a rectangular exhibition hall {a} m wide and {b} m tall.',
           f'A rectangular courtyard has sides of {a} m and {b} m. What area needs paving and what is the perimeter?'][j]
        return q, f'Area = {a} × {b} = {a*b} m². Perimeter = 2 × ({a} + {b}) = {2*(a+b)} m.', 'Dimensions and setting'
    if kind=='profit':
        cost=rng.randint(2,99)*100
        p=rng.choice([5,10,12,15,18,20,22,25,30,35,40,45,50])
        sale=cost*(100+p)//100
        q=[f'A book dealer buys a collection for ₹{cost} and sells it for ₹{sale}. Find the profit percentage.',
           f'A bicycle costs a retailer ₹{cost}. What is the percentage profit if it sells for ₹{sale}?',
           f'A shop receives ₹{sale} for a speaker bought for ₹{cost}. Express the profit as a percentage of cost.'][j]
        return q, f'Profit = ₹{sale} − ₹{cost} = ₹{sale-cost}. Profit percentage = ({sale-cost}/{cost}) × 100 = {p}%.', 'Prices and product'
    if kind=='work':
        a,b=rng.sample(range(3,31),2)
        q=[f'Two pumps fill a tank individually in {a} and {b} hours.',
           f'One crew can pave a road in {a} hours and another can pave it in {b} hours.',
           f'Two machines can each process the same batch alone in {a} hours and {b} hours respectively.'][j]
        q+=' How long will they take together at constant, additive rates?'
        return q, f'Together they finish 1/{a} + 1/{b} of the job per hour. Time = 1 / (1/{a} + 1/{b}) = {Fraction(a*b,a+b)} hours.', 'Individual work rates'
    if kind=='python':
        a,b,c=sorted(rng.sample(range(-20,80),3))
        data=[a,c,b,c,a]
        rng.shuffle(data)
        field=['scores','temperatures','balances'][j]
        q=f'Write a Python function second({field}) to return the second largest distinct integer without sort or sorted. Return None if absent. Test with {data}.'
        code=[f'    values = set({field})\n    if len(values) < 2:\n        return None\n    values.remove(max(values))\n    return max(values)',
              f'    if not {field}:\n        return None\n    top = max({field})\n    return max((x for x in {field} if x < top), default=None)',
              f'    first = runner = None\n    for x in {field}:\n        if first is None or x > first:\n            runner, first = first, x\n        elif x != first and (runner is None or x > runner):\n            runner = x\n    return runner'][j]
        return q, f'def second({field}):\n{code}\n\nprint(second({data}))  # {b}', 'Algorithm and test input'
    if kind=='deadlock':
        x,y=[('printer','scanner'),('file lock','database lock'),('tape drive','network adapter')][j]
        q=[f'Two processes each hold a device and request the other device ({x} and {y}). Define deadlock and explain its four necessary conditions here.',
           f'One thread holds a {x} and waits for a {y}. A second thread does the reverse. Explain deadlock and identify the four necessary conditions.',
           f'A backup job and a restore job acquire a {x} and a {y} in opposite orders. What is deadlock? Explain the four conditions needed for this risk to become a deadlock.'][j]
        key=f'Deadlock means each waits indefinitely for a resource held by the other. Mutual exclusion means each resource has one owner. Hold and wait means each keeps one while requesting another. No preemption means resources cannot be forcibly taken. Circular wait occurs when the {x} owner waits for the {y} owner and vice versa.'
        return q,key,'Resource allocation scenario'
    if kind=='java':
        base,child,name,typ=[('Printer','PhotoPrinter','print','String'),('Player','VideoPlayer','play','int'),('Shape','Circle','draw','double')][j]
        q=f'Explain Java method overloading and overriding using {base} and {child}. Show {name}() and {name}({typ}), then override the no-argument method.'
        code=f"""class {base} {{
    String {name}() {{ return "base"; }}
    String {name}({typ} value) {{ return "input " + value; }}
}}
class {child} extends {base} {{
    @Override String {name}() {{ return "child"; }}
}}"""
        return q, f'{code}\n\nOverloading uses different parameter lists in {base}, selected at compile time. Overriding replaces the inherited no-argument implementation in {child}. Runtime dispatch selects it even through a {base} reference.', 'Class hierarchy and signatures'


def construct(kind, seed, count, analysis):
    items=[]
    seen=set()
    for i in range(count*10):
        q,key,aspect=exercise(kind,len(items))
        signature=tuple(sorted(re.findall(r'\d+',q))) if kind not in ('java','deadlock') else q
        if signature in seen or (kind=='quadratic' and re.sub(r'\s','',q[q.index('x²'):-1]) in re.sub(r'\s','',seed)):
            continue
        seen.add(signature)
        items.append(dict(variation_id=len(items)+1, question=q, answer_key=key,
                          changed_aspect=aspect, learning_objective=seed,
                          difficulty=analysis['difficulty'], cognitive_operation=analysis['question_type'],
                          similarity_score=calculate_similarity(seed,q)))
        if len(items)==count:
            break
    return items
