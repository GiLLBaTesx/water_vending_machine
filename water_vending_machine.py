#!/usr/bin/env python3
import time
import threading
from flask import Flask, render_template_string, request, jsonify
import warnings
import sqlite3
from datetime import datetime, timedelta
import os

# Suppress warnings
warnings.filterwarnings("ignore")

# ===== DATABASE CONFIGURATION =====
DB_FILE = "water_vending.db"

# ===== DATABASE FUNCTIONS =====
def init_database():
    """Initialize the SQLite database"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                balance REAL DEFAULT 0.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                transaction_type TEXT NOT NULL,
                amount REAL NOT NULL,
                water_type TEXT,
                quantity REAL,
                transaction_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')
        
        # Create water_prices table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS water_prices (
                water_type TEXT PRIMARY KEY,
                price_per_liter REAL NOT NULL,
                description TEXT
            )
        ''')
        
        # Insert default water prices
        default_prices = [
            ('mineral', 0.50, 'Natural Mineral Water'),
            ('purified', 0.35, 'Purified Drinking Water'),
            ('sparkling', 0.65, 'Sparkling Mineral Water')
        ]
        
        cursor.executemany('''
            INSERT OR IGNORE INTO water_prices (water_type, price_per_liter, description)
            VALUES (?, ?, ?)
        ''', default_prices)
        
        # Create test user if not exists
        cursor.execute('''
            INSERT OR IGNORE INTO users (username, balance)
            VALUES ('test_user', 50.0)
        ''')
        
        conn.commit()
        conn.close()
        
        print(f"✓ Database initialized at {DB_FILE}")
        return True
        
    except Exception as e:
        print(f"❌ Database initialization error: {e}")
        return False

def get_user_balance(username):
    """Get user balance"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('SELECT balance FROM users WHERE username = ?', (username,))
        result = cursor.fetchone()
        conn.close()
        if result:
            return {"success": True, "balance": result[0]}
        return {"success": False, "error": "User not found"}
    except Exception as e:
        return {"success": False, "error": str(e)}

def topup_balance(username, amount):
    """Add balance to user account"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE users 
            SET balance = balance + ?
            WHERE username = ?
        ''', (amount, username))
        
        if cursor.rowcount == 0:
            conn.close()
            return {"success": False, "error": "User not found"}
        
        # Get user_id and record transaction
        cursor.execute('SELECT user_id FROM users WHERE username = ?', (username,))
        user_id = cursor.fetchone()[0]
        
        cursor.execute('''
            INSERT INTO transactions (user_id, transaction_type, amount, transaction_time)
            VALUES (?, 'topup', ?, datetime('now'))
        ''', (user_id, amount))
        
        conn.commit()
        
        # Get updated balance
        cursor.execute('SELECT balance FROM users WHERE username = ?', (username,))
        new_balance = cursor.fetchone()[0]
        
        conn.close()
        return {"success": True, "new_balance": new_balance}
    except Exception as e:
        return {"success": False, "error": str(e)}

def purchase_water(username, water_type, quantity_liters):
    """Process water purchase"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Get user info
        cursor.execute('SELECT user_id, balance FROM users WHERE username = ?', (username,))
        user_result = cursor.fetchone()
        
        if not user_result:
            conn.close()
            return {"success": False, "error": "User not found"}
        
        user_id, balance = user_result
        
        # Get water price
        cursor.execute('SELECT price_per_liter FROM water_prices WHERE water_type = ?', (water_type,))
        price_result = cursor.fetchone()
        
        if not price_result:
            conn.close()
            return {"success": False, "error": "Water type not available"}
        
        price_per_liter = price_result[0]
        total_price = price_per_liter * quantity_liters
        
        # Check balance
        if balance < total_price:
            conn.close()
            return {"success": False, "error": "Insufficient balance"}
        
        # Update user balance
        cursor.execute('''
            UPDATE users 
            SET balance = balance - ?
            WHERE user_id = ?
        ''', (total_price, user_id))
        
        # Record transaction
        cursor.execute('''
            INSERT INTO transactions 
            (user_id, transaction_type, amount, water_type, quantity, transaction_time)
            VALUES (?, 'purchase', ?, ?, ?, datetime('now'))
        ''', (user_id, -total_price, water_type, quantity_liters))
        
        conn.commit()
        
        # Get updated balance
        cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
        new_balance = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "success": True,
            "message": f"Purchased {quantity_liters}L of {water_type} water",
            "total_price": total_price,
            "new_balance": new_balance
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}

def get_water_prices():
    """Get current water prices"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM water_prices')
        
        prices = []
        for row in cursor.fetchall():
            prices.append({
                'type': row[0],
                'price_per_liter': row[1],
                'description': row[2]
            })
        
        conn.close()
        return {"success": True, "prices": prices}
    except Exception as e:
        return {"success": False, "error": str(e)}

def get_recent_transactions(limit=10):
    """Get recent transactions"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                t.transaction_time,
                t.transaction_type,
                t.water_type,
                t.quantity,
                t.amount,
                u.username
            FROM transactions t
            JOIN users u ON t.user_id = u.user_id
            ORDER BY t.transaction_time DESC
            LIMIT ?
        ''', (limit,))
        
        transactions = []
        for row in cursor.fetchall():
            transactions.append({
                'time': row[0],
                'type': row[1],
                'water_type': row[2],
                'quantity': row[3],
                'amount': row[4],
                'username': row[5]
            })
        
        conn.close()
        return {"success": True, "transactions": transactions}
    except Exception as e:
        return {"success": False, "error": str(e)}

# ===== FLASK APPLICATION =====
app = Flask(__name__)

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Water Vending Machine</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
            margin: 0;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        h1 {
            color: #333;
            text-align: center;
            margin-bottom: 30px;
        }
        .water-types {
            display: flex;
            gap: 15px;
            margin-bottom: 30px;
            flex-wrap: wrap;
        }
        .water-card {
            flex: 1;
            min-width: 200px;
            background: #f8f9fa;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            cursor: pointer;
            border: 2px solid transparent;
            transition: all 0.3s;
        }
        .water-card:hover {
            border-color: #667eea;
            transform: translateY(-5px);
        }
        .water-card.selected {
            border-color: #667eea;
            background: #eef2ff;
        }
        .water-price {
            font-size: 24px;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }
        .control-group {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        input, select {
            width: 100%;
            padding: 10px;
            margin: 10px 0;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 16px;
        }
        .btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 12px 24px;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            margin: 5px;
            transition: background 0.3s;
        }
        .btn:hover {
            background: #5a67d8;
        }
        .btn-success {
            background: #48bb78;
        }
        .btn-success:hover {
            background: #38a169;
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            border-radius: 5px;
            display: none;
        }
        .success {
            background: #c6f6d5;
            color: #22543d;
        }
        .error {
            background: #fed7d7;
            color: #742a2a;
        }
        .transactions-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }
        .transactions-table th,
        .transactions-table td {
            padding: 10px;
            border-bottom: 1px solid #ddd;
            text-align: left;
        }
        .transactions-table th {
            background: #f8f9fa;
            color: #333;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>💧 Water Vending Machine</h1>
        
        <div class="water-types" id="waterTypes">
            <!-- Water types will be loaded here -->
        </div>
        
        <div class="control-group">
            <h3>Purchase Water</h3>
            <input type="text" id="username" value="test_user" placeholder="Username">
            <input type="number" id="quantity" value="1" min="0.1" max="20" step="0.1" placeholder="Quantity (Liters)">
            <button class="btn btn-success" onclick="purchaseWater()">Purchase Water</button>
            <button class="btn" onclick="checkBalance()">Check Balance</button>
        </div>
        
        <div class="control-group">
            <h3>User Management</h3>
            <input type="text" id="topupUser" value="test_user" placeholder="Username">
            <input type="number" id="topupAmount" value="10" min="1" step="0.01" placeholder="Amount">
            <button class="btn" onclick="topupBalance()">Top-up Balance</button>
        </div>
        
        <div id="result" class="result"></div>
        
        <h3>Recent Transactions</h3>
        <table class="transactions-table" id="transactionsTable">
            <thead>
                <tr>
                    <th>Time</th>
                    <th>User</th>
                    <th>Type</th>
                    <th>Water Type</th>
                    <th>Quantity</th>
                    <th>Amount</th>
                </tr>
            </thead>
            <tbody>
                <!-- Transactions will be loaded here -->
            </tbody>
        </table>
        <button class="btn" onclick="loadTransactions()" style="margin-top: 15px;">Refresh Transactions</button>
    </div>

    <script>
        let selectedWaterType = 'mineral';
        
        function loadWaterTypes() {
            fetch('/api/water-prices')
                .then(res => res.json())
                .then(data => {
                    if (data.success) {
                        const container = document.getElementById('waterTypes');
                        container.innerHTML = '';
                        
                        data.prices.forEach(price => {
                            const icon = price.type === 'mineral' ? '🏔️' : 
                                        price.type === 'purified' ? '💧' : '✨';
                            
                            const card = document.createElement('div');
                            card.className = `water-card ${price.type === selectedWaterType ? 'selected' : ''}`;
                            card.onclick = () => {
                                selectedWaterType = price.type;
                                document.querySelectorAll('.water-card').forEach(c => c.classList.remove('selected'));
                                card.classList.add('selected');
                            };
                            card.innerHTML = `
                                <div style="font-size: 24px;">${icon}</div>
                                <div style="font-weight: bold; margin: 10px 0;">${price.description}</div>
                                <div class="water-price">$${price.price_per_liter.toFixed(2)}/L</div>
                            `;
                            container.appendChild(card);
                        });
                    }
                });
        }
        
        function showResult(message, isSuccess) {
            const resultDiv = document.getElementById('result');
            resultDiv.textContent = message;
            resultDiv.className = 'result ' + (isSuccess ? 'success' : 'error');
            resultDiv.style.display = 'block';
        }
        
        function purchaseWater() {
            const username = document.getElementById('username').value;
            const quantity = parseFloat(document.getElementById('quantity').value);
            
            if (!username || !quantity || quantity <= 0) {
                showResult('Please enter valid username and quantity', false);
                return;
            }
            
            fetch('/api/purchase', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    username: username,
                    water_type: selectedWaterType,
                    quantity: quantity
                })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    showResult(`✅ Purchase successful! New balance: $${data.new_balance.toFixed(2)}`, true);
                } else {
                    showResult(`❌ Error: ${data.error}`, false);
                }
                loadTransactions();
            });
        }
        
        function checkBalance() {
            const username = document.getElementById('username').value;
            
            fetch(`/api/user-balance?username=${encodeURIComponent(username)}`)
                .then(res => res.json())
                .then(data => {
                    if (data.success) {
                        showResult(`💰 Balance for ${username}: $${data.balance.toFixed(2)}`, true);
                    } else {
                        showResult(`❌ Error: ${data.error}`, false);
                    }
                });
        }
        
        function topupBalance() {
            const username = document.getElementById('topupUser').value;
            const amount = parseFloat(document.getElementById('topupAmount').value);
            
            fetch('/api/topup', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({username: username, amount: amount})
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    showResult(`✅ Top-up successful! New balance: $${data.new_balance.toFixed(2)}`, true);
                } else {
                    showResult(`❌ Error: ${data.error}`, false);
                }
                loadTransactions();
            });
        }
        
        function loadTransactions() {
            fetch('/api/recent-transactions?limit=10')
                .then(res => res.json())
                .then(data => {
                    if (data.success) {
                        const tbody = document.querySelector('#transactionsTable tbody');
                        tbody.innerHTML = '';
                        
                        data.transactions.forEach(trans => {
                            const row = document.createElement('tr');
                            const typeIcon = trans.type === 'purchase' ? '🛒' : '💰';
                            
                            row.innerHTML = `
                                <td>${trans.time}</td>
                                <td>${trans.username}</td>
                                <td>${typeIcon} ${trans.type}</td>
                                <td>${trans.water_type || '-'}</td>
                                <td>${trans.quantity || '-'}</td>
                                <td style="color: ${trans.amount < 0 ? 'red' : 'green'}; font-weight: bold;">
                                    ${trans.amount < 0 ? '-' : '+'}$${Math.abs(trans.amount).toFixed(2)}
                                </td>
                            `;
                            tbody.appendChild(row);
                        });
                    }
                });
        }
        
        // Initialize on page load
        document.addEventListener('DOMContentLoaded', function() {
            loadWaterTypes();
            loadTransactions();
        });
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/water-prices')
def api_water_prices():
    return jsonify(get_water_prices())

@app.route('/api/user-balance')
def api_user_balance():
    username = request.args.get('username', 'test_user')
    return jsonify(get_user_balance(username))

@app.route('/api/topup', methods=['POST'])
def api_topup():
    data = request.get_json()
    username = data.get('username')
    amount = float(data.get('amount', 0.0))
    return jsonify(topup_balance(username, amount))

@app.route('/api/purchase', methods=['POST'])
def api_purchase():
    data = request.get_json()
    username = data.get('username')
    water_type = data.get('water_type', 'mineral')
    quantity = float(data.get('quantity', 1.0))
    return jsonify(purchase_water(username, water_type, quantity))

@app.route('/api/recent-transactions')
def api_recent_transactions():
    limit = request.args.get('limit', default=10, type=int)
    return jsonify(get_recent_transactions(limit))

@app.route('/health')
def health():
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": os.path.exists(DB_FILE)
    })

if __name__ == "__main__":
    print("=" * 60)
    print(" 💧 WATER VENDING MACHINE - SIMPLIFIED VERSION")
    print("=" * 60)
    
    init_database()
    print("✓ Database initialized")
    print("✓ Starting web server...")
    print("✓ Open http://localhost:5000 in your browser")
    
    app.run(host='0.0.0.0', port=5000, debug=True)