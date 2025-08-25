import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect('database.db')

# Create users table
conn.execute('''
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
)
''')

# Create customers table
conn.execute('''
CREATE TABLE customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer TEXT NOT NULL,
    cms TEXT,
    api_key TEXT,
    account_manager TEXT,
    partner TEXT
)
''')

# Insert a test user: admin / password
conn.execute(
    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
    ('admin', generate_password_hash('password'))
)

# Insert some sample customers
sample_customers = [
    ("Young Enterprise Media", "yem.grassfish.tv", "acme-123", "Pontus", "Europos"),
    ("Schaulicht", "ad.grassfish.tv", "globex-abc", "Johannes", "Partner2"),
    ("Swedavia", "swedavia.grassfish.tv", "soylent-xyz", "Julia", "Partner3"),
]
conn.executemany(
    "INSERT INTO customers (customer, cms, api_key, account_manager, partner) VALUES (?, ?, ?, ?, ?)",
    sample_customers
)

conn.commit()
conn.close()

print("Database initialized with test data.")
