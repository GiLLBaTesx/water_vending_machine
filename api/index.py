from flask import Flask, render_template_string, request, jsonify
import sqlite3
import os
import json

app = Flask(__name__)
DB_FILE = os.environ.get('DATABASE_URL', 'water_vending.db').replace('postgresql://', '')

def init_db():
    """Initialize database"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # Create tables
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT, balance REAL)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS transactions
                 (id INTEGER PRIMARY KEY, user_id INTEGER, 
                  type TEXT, amount REAL, water_type TEXT, 
                  quantity REAL, time TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS water_types
                 (type TEXT PRIMARY KEY, price REAL, name TEXT)''')
    
    # Insert default data
    water_types = [
        ('mineral', 0.50, 'Mineral Water'),
        ('purified', 0.35, 'Purified Water'),
        ('sparkling', 0.65, 'Sparkling Water')
    ]
    
    for wt in water_types:
        c.execute("INSERT OR IGNORE INTO water_types VALUES (?, ?, ?)", wt)
    
    c.execute("INSERT OR IGNORE INTO users VALUES (1, 'test_user', 50.0)")
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

# Your HTML template (same as before, but shortened for this example)
HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>Water Vending Machine</title>
    <style>/* Your CSS styles here */</style>
</head>
<body>
    <div class="container">
        <h1>💧 Water Vending Machine</h1>
        <!-- Your HTML content here -->
    </div>
    <script>/* Your JavaScript here */</script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/api/prices')
def get_prices():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT type, price, name FROM water_types")
    prices = [{'type': row[0], 'price': row[1], 'name': row[2]} for row in c.fetchall()]
    conn.close()
    return jsonify(prices)

@app.route('/api/balance/<username>')
def get_balance(username):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT balance FROM users WHERE username = ?", (username,))
    result = c.fetchone()
    conn.close()
    
    if result:
        return jsonify({'success': True, 'balance': result[0]})
    return jsonify({'success': False, 'error': 'User not found'})

@app.route('/api/buy', methods=['POST'])
def buy_water():
    data = request.get_json()
    username = data.get('user')
    water_type = data.get('type')
    quantity = float(data.get('quantity', 1.0))
    
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # Get user
    c.execute("SELECT id, balance FROM users WHERE username = ?", (username,))
    user = c.fetchone()
    if not user:
        conn.close()
        return jsonify({'success': False, 'error': 'User not found'})
    
    user_id, balance = user
    
    # Get water price
    c.execute("SELECT price FROM water_types WHERE type = ?", (water_type,))
    price_result = c.fetchone()
    if not price_result:
        conn.close()
        return jsonify({'success': False, 'error': 'Invalid water type'})
    
    price = price_result[0]
    total = price * quantity
    
    if balance < total:
        conn.close()
        return jsonify({'success': False, 'error': 'Insufficient funds'})
    
    # Process purchase
    c.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (total, user_id))
    c.execute('''INSERT INTO transactions (user_id, type, amount, water_type, quantity)
                 VALUES (?, 'purchase', ?, ?, ?)''', 
              (user_id, -total, water_type, quantity))
    
    conn.commit()
    
    # Get new balance
    c.execute("SELECT balance FROM users WHERE id = ?", (user_id,))
    new_balance = c.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        'success': True,
        'message': f'Purchased {quantity}L of {water_type} for ${total:.2f}',
        'balance': new_balance
    })

# Vercel requires this
if __name__ == '__main__':
    app.run()