from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import psycopg2
import os
import json
from datetime import datetime

app = Flask(__name__, static_folder='static')
CORS(app)

DATABASE_URL = os.environ.get('DATABASE_URL', '')

def get_db():
    conn = psycopg2.connect(DATABASE_URL)
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS stock_items (
            item_code VARCHAR(100) PRIMARY KEY,
            description TEXT,
            current_stock FLOAT DEFAULT 0,
            reorder_level FLOAT DEFAULT 0,
            reorder_qty FLOAT DEFAULT 0,
            grp VARCHAR(100),
            updated_at TIMESTAMP DEFAULT NOW()
        )
    """)
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sales_data (
            id SERIAL PRIMARY KEY,
            item_code VARCHAR(100),
            description TEXT,
            year INT,
            month INT,
            sales_qty FLOAT DEFAULT 0,
            sales_amount FLOAT DEFAULT 0,
            grp VARCHAR(100),
            UNIQUE(item_code, year, month)
        )
    """)
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS po_data (
            id SERIAL PRIMARY KEY,
            doc_no VARCHAR(100),
            doc_date DATE,
            supplier TEXT,
            item_code VARCHAR(100),
            orig_qty FLOAT DEFAULT 0,
            transfer_qty FLOAT DEFAULT 0,
            os_qty FLOAT DEFAULT 0,
            delivery_date DATE,
            updated_at TIMESTAMP DEFAULT NOW()
        )
    """)
    
    conn.commit()
    cur.close()
    conn.close()

# ── STOCK ENDPOINTS ──────────────────────────────────────────
@app.route('/api/stock/sync/batch', methods=['POST'])
def sync_stock_batch():
    data = request.json
    items = data.get('items', [])
    clear = data.get('clear', False)
    
    conn = get_db()
    cur = conn.cursor()
    
    if clear:
        cur.execute("DELETE FROM stock_items")
    
    for item in items:
        cur.execute("""
            INSERT INTO stock_items (item_code, description, current_stock, reorder_level, reorder_qty, grp)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (item_code) DO UPDATE SET
                description = EXCLUDED.description,
                current_stock = EXCLUDED.current_stock,
                reorder_level = EXCLUDED.reorder_level,
                reorder_qty = EXCLUDED.reorder_qty,
                grp = EXCLUDED.grp,
                updated_at = NOW()
        """, (item.get('itemCode'), item.get('description'), item.get('currentStock', 0),
              item.get('reorderLevel', 0), item.get('reorderQty', 0), item.get('group', '')))
    
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({'status': 'ok', 'count': len(items)})

@app.route('/api/stock', methods=['GET'])
def get_stock():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT item_code, description, current_stock, reorder_level, reorder_qty, grp, updated_at
        FROM stock_items ORDER BY item_code
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    
    last_sync = rows[0][6].strftime('%d/%m/%Y %H:%M') if rows else 'Never'
    items = [{'itemCode': r[0], 'description': r[1], 'currentStock': r[2],
              'reorderLevel': r[3], 'reorderQty': r[4], 'group': r[5]} for r in rows]
    return jsonify({'items': items, 'lastSync': last_sync})

# ── SALES ENDPOINTS ──────────────────────────────────────────
@app.route('/api/sales/sync/batch', methods=['POST'])
def sync_sales_batch():
    data = request.json
    items = data.get('items', [])
    clear = data.get('clear', False)
    
    conn = get_db()
    cur = conn.cursor()
    
    if clear:
        cur.execute("DELETE FROM sales_data")
    
    for item in items:
        cur.execute("""
            INSERT INTO sales_data (item_code, description, year, month, sales_qty, sales_amount, grp)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (item_code, year, month) DO UPDATE SET
                sales_qty = sales_data.sales_qty + EXCLUDED.sales_qty,
                sales_amount = sales_data.sales_amount + EXCLUDED.sales_amount
        """, (item.get('itemCode'), item.get('description'), item.get('year'),
              item.get('month'), item.get('salesQty', 0), item.get('salesAmount', 0),
              item.get('group', '')))
    
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({'status': 'ok', 'count': len(items)})

@app.route('/api/sales', methods=['GET'])
def get_sales():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.item_code, COALESCE(i.description, s.description) as description,
               s.year, s.month, s.sales_qty, s.sales_amount, COALESCE(i.grp, s.grp) as grp
        FROM sales_data s
        LEFT JOIN stock_items i ON i.item_code = s.item_code
        ORDER BY s.item_code, s.year, s.month
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([{'itemCode': r[0], 'description': r[1], 'year': r[2],
                     'month': r[3], 'salesQty': float(r[4] or 0),
                     'salesAmount': float(r[5] or 0), 'group': r[6]} for r in rows])

# ── PO ENDPOINTS ──────────────────────────────────────────────
@app.route('/api/po/sync/batch', methods=['POST'])
def sync_po_batch():
    data = request.json
    items = data.get('items', [])
    clear = data.get('clear', False)
    
    conn = get_db()
    cur = conn.cursor()
    
    if clear:
        cur.execute("DELETE FROM po_data")
    
    for item in items:
        doc_date = item.get('docDate', '')
        delivery_date = item.get('deliveryDate', '')
        
        try:
            doc_date = datetime.strptime(str(doc_date)[:10], '%Y-%m-%d').date() if doc_date else None
        except:
            doc_date = None
        try:
            delivery_date = datetime.strptime(str(delivery_date)[:10], '%Y-%m-%d').date() if delivery_date else None
        except:
            delivery_date = None
        
        cur.execute("""
            INSERT INTO po_data (doc_no, doc_date, supplier, item_code, orig_qty, transfer_qty, os_qty, delivery_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (item.get('docNo'), doc_date, item.get('supplier'), item.get('itemCode'),
              item.get('origQty', 0), item.get('transferQty', 0), item.get('osQty', 0), delivery_date))
    
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({'status': 'ok', 'count': len(items)})

@app.route('/api/po', methods=['GET'])
def get_po():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT doc_no, doc_date, supplier, item_code, orig_qty, transfer_qty, os_qty, delivery_date
        FROM po_data ORDER BY doc_date
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    
    return jsonify([{
        'docNo': r[0],
        'docDate': r[1].strftime('%Y-%m-%d') if r[1] else '',
        'supplier': r[2],
        'itemCode': r[3],
        'origQty': float(r[4] or 0),
        'transferQty': float(r[5] or 0),
        'osQty': float(r[6] or 0),
        'deliveryDate': r[7].strftime('%Y-%m-%d') if r[7] else ''
    } for r in rows])

@app.route('/api/po/suppliers', methods=['GET'])
def get_suppliers():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT supplier FROM po_data WHERE supplier IS NOT NULL ORDER BY supplier")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([r[0] for r in rows])

# ── STATIC FILES ──────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
