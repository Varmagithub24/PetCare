from flask import Flask, render_template, request, redirect, session, jsonify
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
import jwt
import datetime

app = Flask(__name__)
CORS(app, origins=["http://127.0.0.1:5500"], supports_credentials=True)
app.secret_key = 'petcare-secret-key-2025'
JWT_SECRET_KEY = 'petcare-jwt-secret-key-2025'

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'Mysql',
    'database': 'petcare_db'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

def verify_db_connection():
    try:
        conn = get_db_connection()
        conn.close()
        print("Database connection successful.")
    except Exception as e:
        print(f"Database connection failed: {str(e)}")
        raise

def create_tables():
    verify_db_connection()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            first_name VARCHAR(255) NOT NULL,
            last_name VARCHAR(255) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            phone VARCHAR(20),
            password VARCHAR(255) NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            price DECIMAL(10, 2) NOT NULL,
            image_url VARCHAR(255)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            species VARCHAR(255),
            breed VARCHAR(255),
            age INT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    cursor.close()
    conn.close()

def generate_access_token(user_id):
    payload = {
        'user_id': user_id,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        'iat': datetime.datetime.utcnow()
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm='HS256')
    return token

def verify_access_token(token):
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=['HS256'])
        return payload['user_id']
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

@app.route('/')
def home():
    return render_template('homepage.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form.get('firstName')
        last_name = request.form.get('lastName')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            query = "INSERT INTO users (first_name, last_name, email, phone, password) VALUES (%s, %s, %s, %s, %s)"
            cursor.execute(query, (first_name, last_name, email, phone, hashed_password))
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return jsonify({'success': True, 'message': 'Registration successful'})
            
        except mysql.connector.IntegrityError:
            return jsonify({'success': False, 'message': 'Email already exists'}), 400
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM users WHERE email = %s"
            cursor.execute(query, (email,))
            user = cursor.fetchone()
            
            cursor.close()
            conn.close()
            
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['user_name'] = f"{user['first_name']} {user['last_name']}"
                access_token = generate_access_token(user['id'])
                return jsonify({'success': True, 'access_token': access_token})
            else:
                return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
                
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    return render_template('login.html')

@app.route('/shop')
def shop():
    return render_template('shop.html')

@app.route('/cart')
def cart():
    return render_template('cart.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('dashboard.html')

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = "SELECT first_name, last_name, email, phone FROM users WHERE id = %s"
    cursor.execute(query, (session['user_id'],))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        return render_template('profile.html', user=user)
    else:
        return redirect('/login')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/api/pets', methods=['GET'])
def get_pets():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = "SELECT id, name, species, breed, age FROM pets WHERE user_id = %s"
        cursor.execute(query, (user_id,))
        pets = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({'success': True, 'pets': pets})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/pets', methods=['POST'])
def add_pet():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    data = request.get_json()
    name = data.get('name')
    species = data.get('species')
    breed = data.get('breed')
    age = data.get('age')

    if not name or not species or age is None:
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = "INSERT INTO pets (user_id, name, species, breed, age) VALUES (%s, %s, %s, %s, %s)"
        cursor.execute(query, (user_id, name, species, breed, age))
        conn.commit()

        pet_id = cursor.lastrowid

        cursor.close()
        conn.close()

        return jsonify({'success': True, 'pet_id': pet_id})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/pets/<int:pet_id>', methods=['DELETE'])
def delete_pet(pet_id):
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = "DELETE FROM pets WHERE id = %s AND user_id = %s"
        cursor.execute(query, (pet_id, user_id))
        conn.commit()

        deleted = cursor.rowcount > 0

        cursor.close()
        conn.close()

        if deleted:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'message': 'Pet not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/cart', methods=['GET'])
def get_cart():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT ci.id, ci.product_id, ci.quantity, p.name, p.description, p.price, p.image_url
            FROM cart_items ci
            JOIN products p ON ci.product_id = p.id
            WHERE ci.user_id = %s
        """
        cursor.execute(query, (user_id,))
        cart_items = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({'success': True, 'cart_items': cart_items})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/cart', methods=['POST'])
def add_to_cart():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)

    if not product_id:
        return jsonify({'success': False, 'message': 'Product ID required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if item already in cart
        check_query = "SELECT id, quantity FROM cart_items WHERE user_id = %s AND product_id = %s"
        cursor.execute(check_query, (user_id, product_id))
        existing_item = cursor.fetchone()

        if existing_item:
            # Update quantity
            update_query = "UPDATE cart_items SET quantity = quantity + %s WHERE id = %s"
            cursor.execute(update_query, (quantity, existing_item[0]))
        else:
            # Add new item
            insert_query = "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s, %s, %s)"
            cursor.execute(insert_query, (user_id, product_id, quantity))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/cart/<int:item_id>', methods=['PUT'])
def update_cart_item(item_id):
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    data = request.get_json()
    quantity = data.get('quantity')

    if quantity is None or quantity < 0:
        return jsonify({'success': False, 'message': 'Valid quantity required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        if quantity == 0:
            # Remove item
            delete_query = "DELETE FROM cart_items WHERE id = %s AND user_id = %s"
            cursor.execute(delete_query, (item_id, user_id))
        else:
            # Update quantity
            update_query = "UPDATE cart_items SET quantity = %s WHERE id = %s AND user_id = %s"
            cursor.execute(update_query, (quantity, item_id, user_id))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/cart/<int:item_id>', methods=['DELETE'])
def remove_cart_item(item_id):
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = "DELETE FROM cart_items WHERE id = %s AND user_id = %s"
        cursor.execute(query, (item_id, user_id))
        conn.commit()

        deleted = cursor.rowcount > 0

        cursor.close()
        conn.close()

        if deleted:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'message': 'Cart item not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/profile', methods=['GET'])
def get_profile():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({'success': False, 'message': 'Access token required'}), 401

    token = auth_header.split(' ')[1]
    user_id = verify_access_token(token)
    if not user_id:
        return jsonify({'success': False, 'message': 'Invalid or expired token'}), 401

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = "SELECT first_name, last_name, email, phone FROM users WHERE id = %s"
        cursor.execute(query, (user_id,))
        user = cursor.fetchone()

        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404

        cursor.close()
        conn.close()

        return jsonify({'success': True, 'user': user})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500



if __name__ == '__main__':
    create_tables()
    app.run(debug=True)