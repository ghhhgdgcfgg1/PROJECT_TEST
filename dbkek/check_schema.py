from db import get_db

conn = get_db()
print("USERS:", conn.execute("PRAGMA table_info(users)").fetchall())
print("EVENTS:", conn.execute("PRAGMA table_info(events)").fetchall())
conn.close()