from pathlib import Path
import sys,time,json,uuid
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable
from backend.app.main import app
from database.connection import engine,get_db
from database.models import Question,Variation
questions="""Explain the difference between a stack and a queue with real-world examples.
Explain database normalization and its role in reducing data redundancy with a suitable example.
What is deadlock in an operating system? Explain the four necessary conditions for deadlock.
Explain the difference between supervised and unsupervised learning with suitable applications.
Compare TCP and UDP in terms of reliability, speed, and real-world applications.
Solve the quadratic equation x² - 7x + 12 = 0 using the factorization method.
A rectangular garden has a length of 24 meters and a width of 16 meters. Calculate its area and perimeter.
A car of mass 1200 kg is moving at a velocity of 20 m/s. Calculate its kinetic energy.
A shopkeeper purchases a product for ₹800 and sells it for ₹1000. Calculate the profit percentage.
A can complete a task in 12 days and B can complete the same task in 18 days. How many days will they take to complete it together?
Write a Python program to find the second largest distinct element in a list without using the built-in sort function.
Explain method overloading and method overriding in Java with suitable code examples.
Explain how CPU cache memory improves processor performance by reducing memory access time.""".splitlines()
source="CPU cache is a small, high-speed memory located close to the processor. It stores frequently accessed data and instructions, reducing the need to retrieve them from slower main memory. Cache memory is commonly organized into L1, L2 and L3 levels."
out=Path('qa_after')
out.mkdir(exist_ok=True)
with engine.connect() as conn,TestClient(app) as client:
    for table in [Question.__table__,Variation.__table__]:
        sql=str(CreateTable(table).compile(engine)).replace("CREATE TABLE","CREATE TEMP TABLE")
        conn.exec_driver_sql(sql)
    conn.commit()
    def session():
        with Session(bind=conn) as db: yield db
    app.dependency_overrides[get_db]=session
    for i in map(int,sys.argv[1:]):
        start=time.monotonic()
        for _ in range(10):
            r=client.post('/generate',headers={'X-Job-ID':uuid.uuid4().hex},json=dict(question=questions[i-1],num_variations=3,reference_text=source if i==13 else ''))
            if r.status_code!=429:break
            time.sleep(3)
        data=r.json()
        items=data.get('variations',[])
        with Session(bind=conn) as db:
            saved=db.query(Variation).filter_by(question_id=data.get('question_id',-1)).count()
        result=[r.status_code,round(time.monotonic()-start,1),saved,[[v['question'],v['answer_key']] for v in items] or data.get('detail')]
        (out/f'{i}.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
        print('RESULT',i,result[:3],flush=True)
    conn.rollback()
    for table in ['variations','questions']:conn.exec_driver_sql('DROP TABLE pg_temp.'+table)
    conn.commit()
