import ast, json, re, subprocess
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

def data(i):
    return json.loads(Path(f'qa_after/{i}.json').read_text(encoding='utf8'))

for i in range(1,14):
    status,t,count,items=data(i)
    assert status==200 and count==len(items)==len(set(q for q,a in items))==3
    for q,a in items:
        assert q and a
        vals=list(map(int,re.findall(r'[0-9]+', q)))
        if i==6:
            b,c=map(int,re.search(r'x²([+-]\d+)x([+-]\d+)=0',q.replace(' ','')).groups())
            x,y=map(int,re.findall(r'x = (-?\d+)',a))
            assert x+y==-b and x*y==c and x!=y
        if i==7:
            w,h=vals
            assert list(map(int,re.findall(r'= (\d+) m',a)))==[w*h,2*(w+h)]
        if i==8:
            m=Fraction(re.search(r'([\d.]+) kg',q)[1])
            v=Fraction(re.search(r'([\d.]+) m/s',q)[1])
            assert Fraction(re.search(r'= ([\d.]+) J',a)[1])==m*v*v/2
        if i==9:
            cost,sale=sorted(vals)
            assert int(re.search(r'(\d+)%',a)[1])*cost==100*(sale-cost)
        if i==10:
            x,y=vals
            assert Fraction(a.split(' = ')[-1].split()[0])*(Fraction(1,x)+Fraction(1,y))==1
        if i==11:
            # Execute only reviewed, locally authored algorithms, never free-form model output.
            from ai.exercises import exercise
            src=a.split('\n\nprint(')[0]
            assert src in [exercise('python',idx)[1].split('\n\nprint(')[0] for idx in range(3)]
            ns={}
            exec(src,ns)
            for arr in [[],[1],[4,4],[-1,-2,-2],[1,5,5,3],[0,-1,0],ast.literal_eval(q[q.index('['):-1])]:
                expect=sorted(set(arr),reverse=True)
                assert ns['second'](arr)==(expect[1] if len(expect)>1 else None)
        if i==12:
            from ai.exercises import exercise
            assert any(exercise('java',j)[:2]==(q,a) for j in range(3))
            src=a.split('\n\n')[0]
            parent,child=re.findall('class (\\w+)',src)
            method=re.search(r'String (\w+)\(',src)[1]
            arg='"a"' if 'String value' in src else '3'
            with TemporaryDirectory() as d:
                p=Path(d)/'Check.java'
                p.write_text(src+f'''
class Check {{
 public static void main(String[] args) {{
  {parent} v = new {child}();
  if (!v.{method}().equals("child") || !v.{method}({arg}).startsWith("input ")) throw new AssertionError();
 }}
}}
''')
                subprocess.run(['javac','-proc:none',str(p)],check=True)
                subprocess.run(['java','-cp',d,'Check'],check=True)
    print('PASS',i,count,t)
