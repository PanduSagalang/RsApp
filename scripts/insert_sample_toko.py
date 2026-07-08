import sqlite3

conn = sqlite3.connect('database.db')
cur = conn.cursor()
cur.execute("INSERT INTO toko (nama_toko) VALUES ('Toko Contoh A')")
cur.execute("INSERT INTO toko (nama_toko) VALUES ('Toko Contoh B')")
conn.commit()
cur.execute("SELECT id, nama_toko FROM toko")
rows = cur.fetchall()
for r in rows:
    print(r)
conn.close()
