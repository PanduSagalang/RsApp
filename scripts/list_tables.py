import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table'")
rows = c.fetchall()
if not rows:
    print('No tables found')
else:
    for r in rows:
        print(r[0])
