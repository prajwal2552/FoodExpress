import os
import secrets
from pathlib import Path
from uuid import uuid4
from decimal import Decimal
from flask import Flask, render_template, request, redirect, url_for, session
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection

app = Flask(__name__)

def load_secret_key():
    key = os.environ.get('FLASK_SECRET_KEY')
    if key:
        return key
    path = Path(__file__).resolve().parent / '.secret_key'
    try:
        with path.open('x') as file:
            file.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text().strip()

app.secret_key = load_secret_key()
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'


def login_error(message):
    return render_template('login.html', error=message, message=message)


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/menu')
def menu():
    connection = get_db_connection()
    if connection is None:
        return 'Database connection failed!', 500
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM food_item WHERE availability = 1')
        foods = cursor.fetchall()
        return render_template('menu.html', foods=foods)
    except Error:
        app.logger.exception('Menu failed')
        return 'Unable to load menu.', 500
    finally:
        cursor.close()
        connection.close()


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    phone = request.form.get('phone', '').strip()
    password = request.form.get('password', '')
    if not name or not email or len(password) < 8:
        return render_template('register.html', message='Enter valid details and a password of at least 8 characters.')
    if len(phone) != 10 or not phone.isascii() or not phone.isdigit():
        return render_template('register.html', message='Enter a valid 10-digit phone number.')
    connection = get_db_connection()
    if connection is None:
        return 'Database connection failed!', 500
    cursor = connection.cursor()
    try:
        cursor.execute('''INSERT INTO customer
            (customer_name, email, phone, password_hash)
            VALUES (%s, %s, %s, %s)''',
            (name, email, phone, generate_password_hash(password)))
        connection.commit()
        return render_template('register.html', message='Registration successful! Please log in.')
    except Error as exc:
        connection.rollback()
        app.logger.exception('Registration failed')
        message = 'Email or phone already registered.' if exc.errno == 1062 else 'Registration failed.'
        return render_template('register.html', message=message)
    finally:
        cursor.close()
        connection.close()


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    if not email or not password:
        return login_error('Enter your email and password.')
    connection = get_db_connection()
    if connection is None:
        return login_error('Database connection failed.'), 500
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM customer WHERE email = %s', (email,))
        customer = cursor.fetchone()
        if not customer or not customer.get('password_hash'):
            return login_error('Invalid email or password.')
        try:
            valid = check_password_hash(customer['password_hash'], password)
        except (ValueError, TypeError):
            valid = False
        if not valid:
            return login_error('Invalid email or password.')
        session.clear()
        session['customer_id'] = customer['customer_id']
        session['customer_name'] = customer['customer_name']
        return redirect(url_for('home'))
    except Error:
        app.logger.exception('Login failed')
        return login_error('Login failed. Please try again.'), 500
    finally:
        cursor.close()
        connection.close()


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/add_to_cart/<int:food_id>', methods=['POST'])
def add_to_cart(food_id):
    if 'customer_id' not in session:
        return redirect(url_for('login'))
    connection = get_db_connection()
    if connection is None:
        return 'Database connection failed!', 500
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute('SELECT food_id FROM food_item WHERE food_id = %s AND availability = 1', (food_id,))
        if not cursor.fetchone():
            return 'Food item unavailable!', 404
        cart = session.get('cart', {})
        key = str(food_id)
        cart[key] = min(cart.get(key, 0) + 1, 99)
        session['cart'] = cart
        return redirect(url_for('menu'))
    except Error:
        app.logger.exception('Add to cart failed')
        return 'Unable to add item.', 500
    finally:
        cursor.close()
        connection.close()


def load_cart(cursor, cart, strict=False):
    items = []
    total = Decimal('0.00')
    for food_id, quantity in cart.items():
        if not isinstance(quantity, int) or not 1 <= quantity <= 99:
            raise ValueError('Invalid cart quantity.')
        cursor.execute('SELECT * FROM food_item WHERE food_id = %s', (food_id,))
        food = cursor.fetchone()
        if not food or not food['availability']:
            if strict:
                raise ValueError('A food item is unavailable. Return to your cart.')
            continue
        food['quantity'] = quantity
        food['subtotal'] = food['price'] * quantity
        total += food['subtotal']
        items.append(food)
    return items, total


@app.route('/cart')
def view_cart():
    if 'customer_id' not in session:
        return redirect(url_for('login'))
    connection = get_db_connection()
    if connection is None:
        return 'Database connection failed!', 500
    cursor = connection.cursor(dictionary=True)
    try:
        cart = session.get('cart', {})
        items, total = load_cart(cursor, cart)
        session['cart'] = {str(food['food_id']): food['quantity'] for food in items}
        return render_template('cart.html', cart_items=items, total=total)
    except (Error, ValueError):
        app.logger.exception('Cart failed')
        return 'Unable to load cart.', 500
    finally:
        cursor.close()
        connection.close()


@app.route('/update_cart/<int:food_id>/<action>', methods=['POST'])
def update_cart(food_id, action):
    if 'customer_id' not in session:
        return redirect(url_for('login'))
    cart = session.get('cart', {})
    key = str(food_id)
    if action not in ('increase', 'decrease', 'remove'):
        return 'Invalid cart action.', 400
    if key in cart:
        if action == 'increase':
            cart[key] = min(cart[key] + 1, 99)
        elif action == 'decrease':
            cart[key] -= 1
            if cart[key] <= 0:
                del cart[key]
        else:
            del cart[key]
    session['cart'] = cart
    return redirect(url_for('view_cart'))

def auto_assign_agent(cursor, order_id):

    cursor.execute("""
        SELECT delivery_id
        FROM delivery
        WHERE order_id = %s
        FOR UPDATE
    """, (order_id,))

    if cursor.fetchone():
        return False

    cursor.execute("""
        SELECT da.agent_id
        FROM delivery_agent da
        WHERE da.availability_status = 'Available'
        AND NOT EXISTS (
            SELECT 1
            FROM delivery d
            WHERE d.agent_id = da.agent_id
            AND d.delivery_status IN (
                'Assigned', 'Picked Up', 'In Transit'
            )
        )
        ORDER BY da.agent_id
        LIMIT 1
        FOR UPDATE
    """)

    agent = cursor.fetchone()

    if not agent:
        return False

    agent_id = (
        agent["agent_id"]
        if isinstance(agent, dict)
        else agent[0]
    )

    cursor.execute("""
        INSERT INTO delivery
        (
            order_id,
            agent_id,
            delivery_status,
            assigned_at
        )
        VALUES (%s, %s, 'Assigned', NOW())
    """, (order_id, agent_id))

    cursor.execute("""
        UPDATE delivery_agent
        SET availability_status = 'Busy'
        WHERE agent_id = %s
    """, (agent_id,))

    return True

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'customer_id' not in session:
        return redirect(url_for('login'))
    cart = session.get('cart', {})
    if not cart:
        return redirect(url_for('view_cart'))
    connection = get_db_connection()
    if connection is None:
        return 'Database connection failed!', 500
    cursor = connection.cursor(dictionary=True)
    try:
        connection.autocommit = False
        items, total = load_cart(cursor, cart, strict=True)
        if request.method == 'GET':
            return render_template('checkout.html', cart_items=items, total=total)
        address = request.form.get('delivery_address', '').strip()
        method = request.form.get('payment_method', '')
        if method == 'COD':
            method = 'Cash'
        if not address or len(address) > 255:
            return 'Enter a valid delivery address.', 400
        if method not in ('Cash', 'UPI', 'Card'):
            return 'Select a valid payment method.', 400
        groups = {}
        for food in items:
            groups.setdefault(food['restaurant_id'], []).append(food)
        order_ids = []
        for restaurant_id, foods in groups.items():
            restaurant_total = sum(food['subtotal'] for food in foods)
            cursor.execute('''INSERT INTO orders
                (customer_id, restaurant_id, order_date, delivery_address, order_status, total_amount)
                VALUES (%s, %s, NOW(), %s, %s, %s)''',
                (session['customer_id'], restaurant_id, address, 'Confirmed', restaurant_total))
            order_id = cursor.lastrowid
            order_ids.append(order_id)
            for food in foods:
                cursor.execute('''INSERT INTO order_details
                    (order_id, food_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)''',
                    (order_id, food['food_id'], food['quantity'], food['price']))
            # Demo only: no actual UPI or card payment is processed.
            status = 'Pending' if method == 'Cash' else 'Success'
            ref = None if method == 'Cash' else 'DEMO-' + uuid4().hex
            cursor.execute('''INSERT INTO payment
                (order_id, amount, payment_method, payment_status, transaction_ref, paid_at)
                VALUES (%s, %s, %s, %s, %s,
                CASE WHEN %s = 'Success' THEN NOW() ELSE NULL END)''',
                (order_id, restaurant_total, method, status, ref, status))
            auto_assign_agent(cursor, order_id)
        connection.commit()
        session.pop('cart', None)
        return render_template('order_success.html', order_ids=order_ids, total=total)
    except ValueError as exc:
        connection.rollback()
        return str(exc), 400
    except Exception:
        connection.rollback()
        app.logger.exception('Checkout failed')
        return 'Order failed. Check the VS Code terminal.', 500
    finally:
        cursor.close()
        connection.close()

@app.route("/my_orders")
def my_orders():

    if "customer_id" not in session:
        return redirect(url_for("login"))

    customer_id = session["customer_id"]

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed!", 500
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                o.order_id,
                r.restaurant_name,
                o.order_date,
                o.total_amount,
                o.order_status,
                p.payment_method,
                p.payment_status,
                d.delivery_status,
                da.agent_name,
                da.phone AS agent_phone,
                da.vehicle_number
            FROM orders o
            JOIN restaurant r
                ON o.restaurant_id = r.restaurant_id
            LEFT JOIN payment p
                ON o.order_id = p.order_id
            LEFT JOIN delivery d
                ON o.order_id = d.order_id
            LEFT JOIN delivery_agent da
                ON d.agent_id = da.agent_id
            WHERE o.customer_id = %s
            ORDER BY o.order_id DESC
        """, (customer_id,))

        orders = cursor.fetchall()

        return render_template(
            "my_orders.html",
            orders=orders
        )

    finally:
        cursor.close()
        connection.close()






# ==============================
# ADMIN LOGIN
# ==============================
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()
        if connection is None:
            return "Database connection failed!", 500
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT *
                FROM admin
                WHERE email = %s
            """, (email,))

            admin = cursor.fetchone()

            if admin and check_password_hash(
                admin["password_hash"], password
            ):
                session.clear()
                session["admin_id"] = admin["admin_id"]
                session["admin_name"] = admin["admin_name"]

                return redirect(url_for("admin_dashboard"))

            return render_template(
                "admin_login.html",
                error="Invalid email or password"
            )

        finally:
            cursor.close()
            connection.close()

    return render_template("admin_login.html")



@app.route("/admin_dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed!", 500
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                (SELECT COUNT(*) FROM customer)
                    AS total_customers,

                (SELECT COUNT(*) FROM orders)
                    AS total_orders,

                (SELECT COALESCE(SUM(amount), 0)
                 FROM payment
                 WHERE payment_status = 'Success')
                    AS total_revenue,

                (SELECT COUNT(*) FROM orders
                 WHERE order_status = 'Pending')
                    AS pending_orders,

                (SELECT COUNT(*) FROM restaurant)
                    AS total_restaurants,

                (SELECT COUNT(*) FROM delivery_agent)
                    AS total_agents
        """)

        stats = cursor.fetchone()

        return render_template(
            "admin_dashboard.html",
            **stats
        )

    finally:
        cursor.close()
        connection.close()




# ==============================
# ADMIN DASHBOARD
# ==============================



# ==============================
# ADMIN LOGOUT
# ==============================

@app.route("/admin_logout", methods=["POST"])
def admin_logout():

    session.clear()

    return redirect(url_for("admin_login"))

# ==================================
# ADMIN MANAGE ORDERS
# ==================================

@app.route("/admin_orders")
def admin_orders():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed!", 500
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                o.order_id,
                c.customer_name,
                r.restaurant_name,
                o.order_date,
                o.total_amount,
                o.order_status,
                p.payment_method,
                p.payment_status,
                d.delivery_status,
                da.agent_name
            FROM orders o

            JOIN customer c
                ON o.customer_id = c.customer_id

            JOIN restaurant r
                ON o.restaurant_id = r.restaurant_id

            LEFT JOIN payment p
                ON o.order_id = p.order_id

            LEFT JOIN delivery d
                ON o.order_id = d.order_id

            LEFT JOIN delivery_agent da
                ON d.agent_id = da.agent_id

            ORDER BY o.order_id DESC
        """)

        orders = cursor.fetchall()

        cursor.execute("""
            SELECT da.agent_id, da.agent_name, da.vehicle_number
            FROM delivery_agent da
            WHERE da.availability_status = 'Available'
            AND NOT EXISTS (
                SELECT 1
                FROM delivery d
                WHERE d.agent_id = da.agent_id
                AND d.delivery_status IN (
                    'Assigned', 'Picked Up', 'In Transit'
                )
            )
            ORDER BY da.agent_name
        """)
        agents = cursor.fetchall()

        return render_template(
            "admin_orders.html",
            orders=orders,
            agents=agents
        )

    finally:
        cursor.close()
        connection.close()

# ==================================
# UPDATE ORDER STATUS
# ==================================

@app.route("/update_order_status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    new_status = request.form.get("order_status")

    allowed_statuses = [
        "Pending",
        "Confirmed",
        "Preparing",
        "Out for Delivery",
        "Delivered",
        "Cancelled"
    ]

    if new_status not in allowed_statuses:
        return "Invalid order status", 400

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor()

    try:
        connection.start_transaction()

        # Get current order status
        cursor.execute("""
            SELECT order_status
            FROM food_ordering_db.orders
            WHERE order_id = %s
            FOR UPDATE
        """, (order_id,))

        result = cursor.fetchone()

        if result is None:
            connection.rollback()
            return "Order not found", 404

        current_status = result[0]

        # No change required
        if current_status == new_status:
            connection.rollback()
            return redirect(url_for("admin_orders"))

        # Prevent changes to completed orders
        if current_status == "Delivered":
            connection.rollback()
            return "Delivered orders cannot be modified", 400

        if current_status == "Cancelled":
            connection.rollback()
            return "Cancelled orders cannot be modified", 400

        # Validate order status transitions
        valid_transitions = {
            "Pending": ["Confirmed", "Cancelled"],
            "Confirmed": ["Preparing", "Cancelled"],
            "Preparing": ["Out for Delivery"],
            "Out for Delivery": ["Delivered"]
        }

        if new_status not in valid_transitions.get(
            current_status, []
        ):
            connection.rollback()
            return "Invalid order status transition", 400

        # Synchronize delivery status
        if new_status == "Out for Delivery":

            cursor.execute("""
                UPDATE food_ordering_db.delivery
                SET delivery_status = 'In Transit',
                    picked_up_at = COALESCE(
                        picked_up_at, NOW()
                    )
                WHERE order_id = %s
                AND delivery_status IN (
                    'Assigned', 'Picked Up'
                )
            """, (order_id,))

            if cursor.rowcount == 0:
                connection.rollback()
                return "Assign a delivery agent first", 400

        # Complete delivery
        if new_status == "Delivered":

            cursor.execute("""
                UPDATE food_ordering_db.delivery
                SET delivery_status = 'Delivered',
                    delivered_at = COALESCE(
                        delivered_at, NOW()
                    )
                WHERE order_id = %s
                AND delivery_status = 'In Transit'
            """, (order_id,))

            if cursor.rowcount == 0:
                connection.rollback()
                return "No active delivery to complete", 400

            # Release delivery agent
            cursor.execute("""
                UPDATE food_ordering_db.delivery_agent da
                JOIN food_ordering_db.delivery d
                    ON da.agent_id = d.agent_id
                SET da.availability_status = 'Available'
                WHERE d.order_id = %s
                AND da.availability_status = 'Busy'
                AND NOT EXISTS (
                    SELECT 1
                    FROM food_ordering_db.delivery d2
                    WHERE d2.agent_id = da.agent_id
                    AND d2.delivery_status IN (
                        'Assigned',
                        'Picked Up',
                        'In Transit'
                    )
                )
            """, (order_id,))

        # Update order status
        cursor.execute("""
            UPDATE food_ordering_db.orders
            SET order_status = %s
            WHERE order_id = %s
        """, (new_status, order_id))

                # Automatically assign available agents
        if new_status in [
            "Confirmed",
            "Preparing",
            "Delivered"
        ]:

            while True:

                # Find an eligible waiting order
                cursor.execute("""
                    SELECT o.order_id
                    FROM food_ordering_db.orders o
                    WHERE o.order_status IN (
                        'Confirmed', 'Preparing'
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM food_ordering_db.delivery d
                        WHERE d.order_id = o.order_id
                    )
                    ORDER BY o.order_date, o.order_id
                    LIMIT 1
                    FOR UPDATE
                """)

                waiting_order = cursor.fetchone()

                if waiting_order is None:
                    break

                # Find an available delivery agent
                cursor.execute("""
                    SELECT da.agent_id
                    FROM food_ordering_db.delivery_agent da
                    WHERE da.availability_status = 'Available'
                    AND NOT EXISTS (
                        SELECT 1
                        FROM food_ordering_db.delivery d
                        WHERE d.agent_id = da.agent_id
                        AND d.delivery_status IN (
                            'Assigned',
                            'Picked Up',
                            'In Transit'
                        )
                    )
                    ORDER BY da.agent_id
                    LIMIT 1
                    FOR UPDATE
                """)

                available_agent = cursor.fetchone()

                if available_agent is None:
                    break

                waiting_order_id = waiting_order[0]
                agent_id = available_agent[0]

                # Create delivery record
                cursor.execute("""
                    INSERT INTO food_ordering_db.delivery
                    (
                        order_id,
                        agent_id,
                        delivery_status,
                        assigned_at
                    )
                    VALUES (%s, %s, 'Assigned', NOW())
                """, (waiting_order_id, agent_id))

                # Mark agent as busy
                cursor.execute("""
                    UPDATE food_ordering_db.delivery_agent
                    SET availability_status = 'Busy'
                    WHERE agent_id = %s
                """, (agent_id,))

                print(
                    "Automatically assigned agent",
                    agent_id,
                    "to order",
                    waiting_order_id
                )

        # Save all changes
        connection.commit()
        
        print("Order ID:", order_id)
        print("Previous Status:", current_status)
        print("Updated Status:", new_status)

    except Exception as e:

        connection.rollback()
        print("Update Error:", e)

        return "Unable to update order status", 500

    finally:

        cursor.close()
        connection.close()

    return redirect(url_for("admin_orders"))


@app.route("/assign_agent/<int:order_id>", methods=["POST"])
def assign_agent(order_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    agent_id = request.form.get("agent_id", type=int)

    if not agent_id:
        return "Please select a delivery agent.", 400

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed!", 500
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute("""
            SELECT order_status
            FROM orders
            WHERE order_id = %s
            FOR UPDATE
        """, (order_id,))

        order = cursor.fetchone()

        if not order or order["order_status"] != "Preparing":
            return "Only preparing orders can be assigned.", 400

        cursor.execute("""
            SELECT availability_status
            FROM delivery_agent
            WHERE agent_id = %s
            FOR UPDATE
        """, (agent_id,))

        agent = cursor.fetchone()

        if not agent or agent["availability_status"] != "Available":
            return "Delivery agent is not available.", 400

        cursor.execute("""
            SELECT delivery_id
            FROM delivery
            WHERE order_id = %s
        """, (order_id,))

        if cursor.fetchone():
            return "Delivery already assigned.", 400

        cursor.execute("""
            SELECT delivery_id
            FROM delivery
            WHERE agent_id = %s
            AND delivery_status IN (
                'Assigned', 'Picked Up', 'In Transit'
            )
        """, (agent_id,))

        if cursor.fetchone():
            return "Agent already has an active delivery.", 400

        cursor.execute("""
            INSERT INTO delivery (
                order_id,
                agent_id,
                delivery_status,
                assigned_at
            )
            VALUES (%s, %s, 'Assigned', NOW())
        """, (order_id, agent_id))

        cursor.execute("""
            UPDATE delivery_agent
            SET availability_status = 'Busy'
            WHERE agent_id = %s
        """, (agent_id,))

        connection.commit()
        
        return redirect(url_for("admin_orders"))

    except Exception as e:
        connection.rollback()
        print("Assignment error:", e)
        return "Unable to assign delivery agent.", 500

    finally:
        if connection.in_transaction:
            connection.rollback()

        cursor.close()
        connection.close()
        
@app.route("/confirm_payment/<int:order_id>", methods=["POST"])
def confirm_payment(order_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE food_ordering_db.payment p
            JOIN food_ordering_db.orders o
                ON p.order_id = o.order_id
            SET p.payment_status = 'Success',
                p.paid_at = NOW()
            WHERE p.order_id = %s
            AND p.payment_method = 'Cash'
            AND p.payment_status = 'Pending'
            AND o.order_status = 'Delivered'
        """, (order_id,))

        if cursor.rowcount == 0:
            connection.rollback()
            return "Payment is not eligible for confirmation", 400

        connection.commit()

        print("Payment confirmed for Order:", order_id)

    except Exception as e:
        connection.rollback()
        print("Payment Error:", e)
        return "Unable to confirm payment", 500

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_orders"))
        
# ==================================
# ADMIN REVENUE REPORT
# ==================================
@app.route("/admin_revenue")
def admin_revenue():
    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT COUNT(*) AS successful_payments,
                   COALESCE(SUM(amount), 0) AS total_revenue,
                   COALESCE(AVG(amount), 0) AS average_payment,
                   COALESCE(MAX(amount), 0) AS highest_payment,
                   COALESCE(MIN(amount), 0) AS lowest_payment
            FROM food_ordering_db.payment
            WHERE payment_status = 'Success'
        """)
        revenue = cursor.fetchone()
        return render_template(
            "admin_revenue.html",
            revenue=revenue, stats=revenue, report=revenue,
            **revenue
        )
    except Error:
        app.logger.exception("Revenue report failed")
        return "Unable to load revenue report", 500
    finally:
        cursor.close()
        connection.close()


@app.route("/admin_restaurant_sales")
def admin_restaurant_sales():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                r.restaurant_name,

                COUNT(o.order_id) AS total_orders,

                SUM(CASE
                    WHEN o.order_status = 'Delivered'
                    THEN 1 ELSE 0
                END) AS delivered_orders,

                SUM(CASE
                    WHEN o.order_status = 'Cancelled'
                    THEN 1 ELSE 0
                END) AS cancelled_orders,

                COALESCE(SUM(p.amount), 0)
                    AS total_revenue,

                COALESCE(AVG(p.amount), 0)
                    AS average_payment

            FROM food_ordering_db.restaurant r

            LEFT JOIN food_ordering_db.orders o
                ON r.restaurant_id = o.restaurant_id

            LEFT JOIN food_ordering_db.payment p
                ON o.order_id = p.order_id
                AND p.payment_status = 'Success'

            GROUP BY r.restaurant_id, r.restaurant_name

            ORDER BY total_revenue DESC
        """)

        sales = cursor.fetchall()

        return render_template(
            "admin_restaurant_sales.html",
            sales=sales
        )

    except Exception as e:
        print("Restaurant Sales Error:", e)
        return "Unable to load restaurant sales", 500

    finally:
        cursor.close()
        connection.close()
        
@app.route("/admin_delivery_report")
def admin_delivery_report():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                da.agent_id,
                da.agent_name,
                da.availability_status,

                COUNT(d.delivery_id)
                    AS total_deliveries,

                SUM(CASE
                    WHEN d.delivery_status = 'Delivered'
                    THEN 1 ELSE 0
                END) AS completed_deliveries,

                SUM(CASE
                    WHEN d.delivery_status IN
                    ('Assigned', 'Picked Up', 'In Transit')
                    THEN 1 ELSE 0
                END) AS active_deliveries,

                ROUND(AVG(
                    CASE
                        WHEN d.delivery_status = 'Delivered'
                        THEN TIMESTAMPDIFF(
                            MINUTE,
                            d.picked_up_at,
                            d.delivered_at
                        )
                    END
                ), 2) AS avg_delivery_minutes

            FROM food_ordering_db.delivery_agent da

            LEFT JOIN food_ordering_db.delivery d
                ON da.agent_id = d.agent_id

            GROUP BY
                da.agent_id,
                da.agent_name,
                da.availability_status

            ORDER BY completed_deliveries DESC
        """)

        agents = cursor.fetchall()

        total_agents = len(agents)

        total_deliveries = sum(
            a["total_deliveries"] for a in agents
        )

        completed_deliveries = sum(
            a["completed_deliveries"] for a in agents
        )

        active_deliveries = sum(
            a["active_deliveries"] for a in agents
        )

        return render_template(
            "admin_delivery_report.html",
            agents=agents,
            total_agents=total_agents,
            total_deliveries=total_deliveries,
            completed_deliveries=completed_deliveries,
            active_deliveries=active_deliveries
        )

    except Exception as e:
        print("Delivery Report Error:", e)
        return "Unable to generate delivery report", 500

    finally:
        cursor.close()
        connection.close()
        
@app.route("/admin_food_items")
def admin_food_items():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                f.food_id,
                f.food_name,
                f.category,
                f.price,
                f.description,
                f.availability,
                f.restaurant_id,
                r.restaurant_name
            FROM food_item f
            JOIN restaurant r
                ON f.restaurant_id = r.restaurant_id
            ORDER BY f.food_id DESC
        """)

        food_items = cursor.fetchall()

        cursor.execute("""
            SELECT restaurant_id, restaurant_name
            FROM restaurant
            ORDER BY restaurant_name
        """)

        restaurants = cursor.fetchall()

        return render_template(
            "admin_food_items.html",
            food_items=food_items,
            restaurants=restaurants
        )

    except Exception as e:
        print("Food Management Error:", e)
        return "Unable to load food items", 500

    finally:
        cursor.close()
        connection.close()
        
@app.route("/admin_add_food", methods=["POST"])
def admin_add_food():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    food_name = request.form.get("food_name", "").strip()
    restaurant_id = request.form.get("restaurant_id", type=int)
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()

    from decimal import Decimal, InvalidOperation

    try:
        price = Decimal(request.form.get("price", "0"))
    except InvalidOperation:
        return "Invalid price!", 400

    if (
        not food_name
        or not restaurant_id
        or not category
        or not price.is_finite()
        or price <= 0
    ):
        return "Please enter valid food details!", 400

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!", 500

    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO food_item
            (
                restaurant_id,
                food_name,
                category,
                price,
                description,
                availability
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            restaurant_id,
            food_name,
            category,
            price,
            description,
            1
        ))

        connection.commit()

        print("New food item added:", food_name)

    except Exception as e:
        connection.rollback()
        print("Add Food Error:", e)
        return "Unable to add food item!", 500

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("admin_food_items"))
        
        
        
        
        
        
if __name__ == '__main__':
    app.run(debug=True)
