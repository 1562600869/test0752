import sqlite3
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'puzzle_shop.db')
DIFFICULTIES = ('入门', '初级', '中级', '高级', '专业')
DIFFICULTIES_STR = '/'.join(DIFFICULTIES)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(f'''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            difficulty TEXT NOT NULL CHECK(difficulty IN ({','.join('?'*len(DIFFICULTIES))})),
            pieces INTEGER NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0
        )
    ''', DIFFICULTIES)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price INTEGER NOT NULL,
            buyer_phone TEXT,
            sale_time TEXT NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')
    conn.commit()
    conn.close()


class RequestHandler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def send_error_json(self, message, status=400):
        self.send_json({'error': message}, status)

    def get_body(self):
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        return json.loads(body.decode('utf-8'))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == '/' or path == '/index.html':
            self.serve_file('index.html')
        elif path == '/app.js':
            self.serve_file('app.js')
        elif path == '/api/products':
            self.get_products()
        elif path == '/api/products/low-stock':
            self.get_low_stock_products()
        elif path == '/api/sales':
            self.get_sales(params)
        elif path == '/api/sales/stats/monthly':
            self.get_monthly_stats()
        elif path == '/api/products/sales-history':
            self.get_product_sales_history(params)
        else:
            self.send_error_json('Not Found', 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/products':
            self.create_product()
        elif path == '/api/sales':
            self.create_sale()
        else:
            self.send_error_json('Not Found', 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/products/'):
            product_id = int(path.split('/')[-1])
            self.update_product(product_id)
        else:
            self.send_error_json('Not Found', 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/products/'):
            product_id = int(path.split('/')[-1])
            self.delete_product(product_id)
        else:
            self.send_error_json('Not Found', 404)

    def serve_file(self, filename):
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        if not os.path.exists(filepath):
            self.send_error_json('File Not Found', 404)
            return
        with open(filepath, 'rb') as f:
            content = f.read()
        self.send_response(200)
        if filename.endswith('.html'):
            self.send_header('Content-Type', 'text/html; charset=utf-8')
        elif filename.endswith('.js'):
            self.send_header('Content-Type', 'application/javascript; charset=utf-8')
        self.end_headers()
        self.wfile.write(content)

    def get_products(self):
        conn = get_db()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM products ORDER BY id DESC')
        rows = cursor.fetchall()
        products = [dict(row) for row in rows]
        conn.close()
        self.send_json(products)

    def get_low_stock_products(self):
        conn = get_db()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM products WHERE stock < 5 ORDER BY stock ASC')
        rows = cursor.fetchall()
        products = [dict(row) for row in rows]
        conn.close()
        self.send_json(products)

    def create_product(self):
        data = self.get_body()
        name = data.get('name', '').strip()
        difficulty = data.get('difficulty', '')
        pieces = data.get('pieces')
        price = data.get('price')
        stock = data.get('stock', 0)

        if not name:
            return self.send_error_json('商品名不能为空')
        if difficulty not in DIFFICULTIES:
            return self.send_error_json(f'难度必须是：{DIFFICULTIES_STR}')
        if not isinstance(pieces, int) or pieces <= 0:
            return self.send_error_json('片数必须是正整数')
        if not isinstance(price, int) or price < 0:
            return self.send_error_json('价格必须是非负整数分')
        if not isinstance(stock, int) or stock < 0:
            return self.send_error_json('库存必须是非负整数')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO products (name, difficulty, pieces, price, stock) VALUES (?, ?, ?, ?, ?)',
            (name, difficulty, pieces, price, stock)
        )
        conn.commit()
        product_id = cursor.lastrowid
        conn.close()
        self.send_json({'id': product_id, 'message': '创建成功'}, 201)

    def update_product(self, product_id):
        data = self.get_body()
        name = data.get('name', '').strip()
        difficulty = data.get('difficulty', '')
        pieces = data.get('pieces')
        price = data.get('price')
        stock = data.get('stock')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM products WHERE id = ?', (product_id,))
        if not cursor.fetchone():
            conn.close()
            return self.send_error_json('商品不存在', 404)

        fields = []
        values = []
        if name:
            fields.append('name = ?')
            values.append(name)
        if difficulty:
            if difficulty not in DIFFICULTIES:
                conn.close()
                return self.send_error_json(f'难度必须是：{DIFFICULTIES_STR}')
            fields.append('difficulty = ?')
            values.append(difficulty)
        if pieces is not None:
            if not isinstance(pieces, int) or pieces <= 0:
                conn.close()
                return self.send_error_json('片数必须是正整数')
            fields.append('pieces = ?')
            values.append(pieces)
        if price is not None:
            if not isinstance(price, int) or price < 0:
                conn.close()
                return self.send_error_json('价格必须是非负整数分')
            fields.append('price = ?')
            values.append(price)
        if stock is not None:
            if not isinstance(stock, int) or stock < 0:
                conn.close()
                return self.send_error_json('库存必须是非负整数')
            fields.append('stock = ?')
            values.append(stock)

        if fields:
            values.append(product_id)
            cursor.execute(f'UPDATE products SET {", ".join(fields)} WHERE id = ?', values)
            conn.commit()
        conn.close()
        self.send_json({'message': '更新成功'})

    def delete_product(self, product_id):
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM products WHERE id = ?', (product_id,))
        if not cursor.fetchone():
            conn.close()
            return self.send_error_json('商品不存在', 404)

        cursor.execute('SELECT COUNT(*) FROM sales WHERE product_id = ?', (product_id,))
        sale_count = cursor.fetchone()[0]
        if sale_count > 0:
            conn.close()
            return self.send_error_json('该商品已有销售记录，无法删除')

        cursor.execute('DELETE FROM products WHERE id = ?', (product_id,))
        conn.commit()
        conn.close()
        self.send_json({'message': '删除成功'})

    def create_sale(self):
        data = self.get_body()
        product_id = data.get('product_id')
        quantity = data.get('quantity')
        unit_price = data.get('unit_price')
        buyer_phone = data.get('buyer_phone', '').strip()

        if not isinstance(product_id, int) or product_id <= 0:
            return self.send_error_json('请选择商品')
        if not isinstance(quantity, int) or quantity <= 0:
            return self.send_error_json('销售数量必须是正整数')
        if not isinstance(unit_price, int) or unit_price < 0:
            return self.send_error_json('售价必须是非负整数分')
        if buyer_phone and not buyer_phone.isdigit():
            return self.send_error_json('手机号必须是纯数字')

        conn = get_db()
        conn.isolation_level = None
        cursor = conn.cursor()
        try:
            cursor.execute('BEGIN')
            cursor.execute('SELECT id, name, stock FROM products WHERE id = ?', (product_id,))
            product = cursor.fetchone()
            if not product:
                conn.execute('ROLLBACK')
                conn.close()
                return self.send_error_json('商品不存在', 404)

            product_name = product[1]
            current_stock = product[2]

            cursor.execute(
                'UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?',
                (quantity, product_id, quantity)
            )
            if cursor.rowcount == 0:
                conn.execute('ROLLBACK')
                conn.close()
                return self.send_error_json(f'库存不足，当前库存：{current_stock}，需要：{quantity}')

            sale_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute(
                'INSERT INTO sales (product_id, quantity, unit_price, buyer_phone, sale_time) VALUES (?, ?, ?, ?, ?)',
                (product_id, quantity, unit_price, buyer_phone or None, sale_time)
            )
            cursor.execute('COMMIT')
            sale_id = cursor.lastrowid
        except Exception as e:
            conn.execute('ROLLBACK')
            conn.close()
            raise
        conn.close()
        self.send_json({'id': sale_id, 'message': '销售成功，库存已扣减'}, 201)

    def get_sales(self, params):
        conn = get_db()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.*, p.name as product_name
            FROM sales s
            JOIN products p ON s.product_id = p.id
            ORDER BY s.sale_time DESC
            LIMIT 100
        ''')
        rows = cursor.fetchall()
        sales = [dict(row) for row in rows]
        conn.close()
        self.send_json(sales)

    def get_monthly_stats(self):
        now = datetime.now()
        month_start = now.strftime('%Y-%m-01 00:00:00')
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT
                COUNT(*) as sale_count,
                COALESCE(SUM(quantity), 0) as total_quantity,
                COALESCE(SUM(quantity * unit_price), 0) as total_amount
            FROM sales
            WHERE sale_time >= ?
        ''', (month_start,))
        row = cursor.fetchone()
        stats = {
            'month': now.strftime('%Y年%m月'),
            'sale_count': row[0],
            'total_quantity': row[1],
            'total_amount': row[2]
        }
        conn.close()
        self.send_json(stats)

    def get_product_sales_history(self, params):
        product_id = params.get('product_id', [None])[0]
        if not product_id:
            return self.send_error_json('请提供商品ID')

        product_id = int(product_id)
        conn = get_db()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT id, name FROM products WHERE id = ?', (product_id,))
        product = cursor.fetchone()
        if not product:
            conn.close()
            return self.send_error_json('商品不存在', 404)

        cursor.execute('''
            SELECT s.*, p.name as product_name
            FROM sales s
            JOIN products p ON s.product_id = p.id
            WHERE s.product_id = ?
            ORDER BY s.sale_time DESC
        ''', (product_id,))
        rows = cursor.fetchall()
        history = {
            'product': dict(product),
            'sales': [dict(row) for row in rows]
        }
        conn.close()
        self.send_json(history)


def main():
    init_db()
    server = HTTPServer(('localhost', 5500), RequestHandler)
    print('拼图玩具店管理系统已启动：http://localhost:5500')
    print('按 Ctrl+C 停止服务')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止')
        server.server_close()


if __name__ == '__main__':
    main()
