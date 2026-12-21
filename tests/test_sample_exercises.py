import re
from fractions import Fraction
import pytest
from ai.exercises import construct, family
from ai.objectives import covers, rule
from ai.scenarios import pair
from ai.question_analyzer import analyze_question


@pytest.mark.parametrize("seed,kind", [
    ("Solve the quadratic equation x² - 5x + 6 = 0 by factorization.", "quadratic"),
    ("A rectangular pool is 25 meters by 10 meters. Find area and perimeter.", "rectangle"),
    ("A dealer buys a desk for ₹500 and sells it for ₹650. Find profit percentage.", "profit"),
    ("A takes 6 days and B takes 9 days to do the same job. How many days together?", "work"),
])
def test_computed_sets(seed, kind):
    assert family(seed) == kind
    items = construct(kind,seed,20,analyze_question(seed))
    assert len(set(v["question"] for v in items)) == 20
    for v in items:
        q,a=v["question"],v["answer_key"]
        if kind=="quadratic":
            x,y=map(int,re.findall(r'x = (-?\d+)',a))
            b,c=map(int,re.search(r'x²([+-]\d+)x([+-]\d+)=0',q.replace(' ','')).groups())
            assert x+y==-b and x*y==c
        else:
            x,y=sorted(map(int,re.findall(r'\d+',q)))
            if kind=="rectangle":
                assert f'= {x*y} m²' in a and f'= {2*(x+y)} m.' in a
            if kind=="profit":
                assert int(re.search(r'(\d+)%',a)[1])*x==100*(y-x)
            if kind=="work":
                assert Fraction(a.split(' = ')[-1].split()[0])==Fraction(x*y,x+y)


def test_comparison_and_scope():
    seed="Explain the difference between a stack and a queue."
    assert analyze_question(seed)["question_type"]=="Comparison"
    assert not covers(rule(seed),"Explain a stack.","Stacks use LIFO.")
    for i in range(3):
        assert covers(rule(seed),*pair('order',('office','requests'),i))
    assert family("A rectangular pool is 25 m by 10 m. Find area and perimeter and diagonal.") is None
    assert family("Calculate profit percentage after discount.") is None
