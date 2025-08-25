from flask import Flask, render_template, request, redirect, url_for, session
from flask import jsonify
import sqlite3
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = 'replace-with-a-secret-key'

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def get_first_customer():
    conn = get_db_connection()
    customer = conn.execute('SELECT * FROM customers ORDER BY id ASC LIMIT 1').fetchone()
    conn.close()
    return customer

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password_hash'], password):
            session['user'] = username
            customer = get_first_customer()
            if customer:
                return redirect(url_for('customer', customer_id=customer['id']))
            else:
                return "No customers in database", 404
        else:
            return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/customer/<int:customer_id>', methods=['GET', 'POST'])
def customer(customer_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = get_db_connection()
    customer = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    search_results = []
    if request.method == 'POST':
        query = request.form['query']
        search_results = conn.execute(
            """
            SELECT * FROM customers
            WHERE lower(customer) LIKE ?
               OR lower(cms) LIKE ?
               OR lower(account_manager) LIKE ?
            """,
            (f'%{query.lower()}%', f'%{query.lower()}%', f'%{query.lower()}%')
        ).fetchall()
    conn.close()
    return render_template('customer.html', customer=customer, search_results=search_results)

@app.route('/tool/<tool_name>/<int:customer_id>')
def tool_placeholder(tool_name, customer_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('tool_placeholder.html', tool_name=tool_name, customer_id=customer_id)

@app.route('/api/search_customers')
def api_search_customers():
    if 'user' not in session:
        return jsonify([])
    query = request.args.get('q', '')
    if not query.strip():
        return jsonify([])
    conn = get_db_connection()
    results = conn.execute("""
        SELECT id, customer, cms, account_manager
        FROM customers
        WHERE lower(customer) LIKE ?
           OR lower(cms) LIKE ?
           OR lower(account_manager) LIKE ?
        ORDER BY customer ASC
        LIMIT 10
        """, (
        f'%{query.lower()}%',
        f'%{query.lower()}%',
        f'%{query.lower()}%',
    )).fetchall()
    conn.close()
    # Return a list of dicts
    return jsonify([
        {
            'id': row['id'],
            'customer': row['customer'],
            'cms': row['cms'],
            'account_manager': row['account_manager']
        } for row in results
    ])

if __name__ == '__main__':
    app.run(debug=True)
