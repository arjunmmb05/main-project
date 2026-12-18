import sqlite3
import pathlib

for p in [pathlib.Path('backend/ivaguard.db'), pathlib.Path('ivaguard.db')]:
    if p.exists():
        conn = sqlite3.connect(p)
        cur = conn.cursor()
        cur.execute("UPDATE exams SET status = 'Monitoring'")
        conn.commit()
        print('Updated exams in', p, 'Rows updated:', cur.rowcount)
        cur.execute("SELECT exam_id, exam_name, status FROM exams")
        print(cur.fetchall())
        conn.close()
