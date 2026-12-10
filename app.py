from flask import Flask, render_template, request, redirect, session, url_for
import mysql.connector

app = Flask(__name__)
app.secret_key = "food_ordering_secret_key"


# MySQL database connection
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Ankush_12_18_@2006",  # Enter your MySQL password if required
        database="food_ordering_db"
    )


# Home page
@app.route("/")
def home():
    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM foods WHERE available = 1")
        foods = cursor.fetchall()
    finally:
        cursor.close()
        db.close()

    return render_template("index.html", foods=foods)


# Menu page

# Menu page with category filtering
@app.route("/menu")
def menu():
    category = request.args.get("category")

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        if category:
            cursor.execute(
                """
                SELECT * FROM foods
                WHERE available = 1 AND category = %s
                """,
                (category,)
            )
        else:
            cursor.execute(
                "SELECT * FROM foods WHERE available = 1"
            )

        foods = cursor.fetchall()

        cursor.execute(
            """
            SELECT DISTINCT category FROM foods
            WHERE available = 1 AND category IS NOT NULL
            ORDER BY category
            """
        )
        categories = [row["category"] for row in cursor.fetchall()]

    finally:
        cursor.close()
        db.close()

    return render_template(
        "menu.html",
        foods=foods,
        categories=categories
    )



# Register page
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]

        db = get_db()
        cursor = db.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO users (name, email, phone, password)
                VALUES (%s, %s, %s, %s)
                """,
                (name, email, phone, password)
            )
            db.commit()

        except mysql.connector.Error:
            db.rollback()
            return "Registration failed. Email may already exist."

        finally:
            cursor.close()
            db.close()

        return redirect(url_for("login"))

    return render_template("register.html")


# Login page
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        db = get_db()
        cursor = db.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s AND password = %s",
                (email, password)
            )
            user = cursor.fetchone()
        finally:
            cursor.close()
            db.close()

        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("menu"))

        return "Invalid email or password."

    return render_template("login.html")


# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))



# Add item to cart
@app.route("/add_to_cart/<int:food_id>", methods=["POST"])
def add_to_cart(food_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id FROM foods WHERE id = %s AND available = 1",
            (food_id,)
        )
        food = cursor.fetchone()

        if not food:
            return "Food item not found or unavailable.", 404

        cart = session.get("cart", {})
        food_id = str(food_id)

        cart[food_id] = int(cart.get(food_id, 0)) + 1
        session["cart"] = cart
        session.modified = True

    finally:
        cursor.close()
        db.close()

    return redirect(url_for("cart"))



# View cart

# View cart
@app.route("/cart")
def cart():
    if "user_id" not in session:
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})
    cart_items = []
    total = 0

    if not cart_data:
        return render_template(
            "cart.html",
            cart_items=[],
            total=0
        )

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        for food_id, quantity in cart_data.items():
            cursor.execute(
                "SELECT * FROM foods WHERE id = %s AND available = 1",
                (int(food_id),)
            )
            food = cursor.fetchone()

            if food:
                quantity = int(quantity)
                food["quantity"] = quantity
                food["subtotal"] = float(food["price"]) * quantity

                total += food["subtotal"]
                cart_items.append(food)

    finally:
        cursor.close()
        db.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )



# Checkout

# Checkout
@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})

    if not cart_data:
        return redirect(url_for("menu"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        total = 0
        items = []

        for food_id, quantity in cart_data.items():
            cursor.execute(
                "SELECT * FROM foods WHERE id = %s AND available = 1",
                (food_id,)
            )
            food = cursor.fetchone()

            if food:
                quantity = int(quantity)

                if quantity < 1:
                    continue

                food["quantity"] = quantity
                food["subtotal"] = float(food["price"]) * quantity

                total += food["subtotal"]
                items.append(food)

        if not items:
            session.pop("cart", None)
            return redirect(url_for("menu"))

        if request.method == "POST":
            address = request.form["address"]
            phone = request.form["phone"]
            payment_method = request.form["payment_method"]

            cursor.execute(
                """
                INSERT INTO orders
                (user_id, customer_name, phone, address, total,
                 payment_method, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    session["user_id"],
                    session["user_name"],
                    phone,
                    address,
                    total,
                    payment_method,
                    "Pending"
                )
            )

            order_id = cursor.lastrowid

            for food in items:
                cursor.execute(
                    """
                    INSERT INTO order_items
                    (order_id, food_id, food_name, quantity, price)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        food["id"],
                        food["name"],
                        food["quantity"],
                        food["price"]
                    )
                )

            db.commit()
            session.pop("cart", None)

            return render_template(
                "success.html",
                order_id=order_id
            )

        return render_template(
            "checkout.html",
            cart_items=items,
            total=total
        )

    except mysql.connector.Error:
        db.rollback()
        return "Order failed. Please check your database tables."

    finally:
        cursor.close()
        db.close()

# My orders

# My orders
@app.route("/my_orders")
def my_orders():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT *
            FROM orders
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (session["user_id"],)
        )
        orders = cursor.fetchall()

    finally:
        cursor.close()
        db.close()

    return render_template("my_orders.html", orders=orders)


# Admin logout

# Admin logout
@app.route("/admin_logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))


# Add new food
@app.route("/add_food", methods=["POST"])
def add_food():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    name = request.form["name"]
    description = request.form["description"]
    price = request.form["price"]
    category = request.form["category"]
    image = request.form.get("image", "")

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO foods
                (name, description, price, category, image, available)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (name, description, price, category, image, 1)
        )
        db.commit()
    except mysql.connector.Error:
        db.rollback()
        return "Could not add food. Check your database columns."
    finally:
        cursor.close()
        db.close()

    return redirect(url_for("admin"))


# Enable or disable food
@app.route("/toggle_food/<int:food_id>", methods=["POST"])
def toggle_food(food_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            UPDATE foods
            SET available = CASE WHEN available = 1 THEN 0 ELSE 1 END
            WHERE id = %s
            """,
            (food_id,)
        )
        db.commit()
    finally:
        cursor.close()
        db.close()

    return redirect(url_for("admin"))


# Delete food
@app.route("/delete_food/<int:food_id>", methods=["POST"])
def delete_food(food_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute("DELETE FROM foods WHERE id = %s", (food_id,))
        db.commit()
    except mysql.connector.Error:
        db.rollback()
        return (
            "Could not delete this food. It may be referenced by existing orders."
        )
    finally:
        cursor.close()
        db.close()

    return redirect(url_for("admin"))


# Update order status
@app.route("/update_order/<int:order_id>", methods=["POST"])
def update_order(order_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    status = request.form.get("status")
    allowed_statuses = [
        "Pending", "Confirmed", "Preparing", "Delivered", "Cancelled"
    ]

    if status not in allowed_statuses:
        return "Invalid order status.", 400

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            "UPDATE orders SET status = %s WHERE id = %s",
            (status, order_id)
        )
        db.commit()
    finally:
        cursor.close()
        db.close()

    return redirect(url_for("admin"))





# About page
@app.route("/about")
def about():
    return render_template("about.html")


# Contact page
@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        message = request.form["message"]

        db = get_db()
        cursor = db.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO contact_messages (name, email, message)
                VALUES (%s, %s, %s)
                """,
                (name, email, message)
            )
            db.commit()
        except mysql.connector.Error:
            db.rollback()
            return "Message submission failed. Please try again."
        finally:
            cursor.close()
            db.close()

        return "Thank you! Your message has been submitted."

    return render_template("contact.html")


# Admin login
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        # Demo admin login
        if email == "admin@foodie.com" and password == "Admin@123":
            session["admin"] = True
            return redirect(url_for("admin"))

        return "Invalid admin email or password."

    return render_template("admin_login.html")


# Admin dashboard

# Admin dashboard
@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        # Get all food dishes
        cursor.execute("SELECT * FROM foods ORDER BY id DESC")
        foods = cursor.fetchall()

        # Get all customer orders
        cursor.execute("SELECT * FROM orders ORDER BY id DESC")
        orders = cursor.fetchall()

        # Calculate dashboard statistics
        food_count = len(foods)
        order_count = len(orders)

        revenue = sum(
            float(order["total"] or 0)
            for order in orders
        )

    finally:
        cursor.close()
        db.close()

    return render_template(
        "admin.html",
        foods=foods,
        orders=orders,
        food_count=food_count,
        order_count=order_count,
        revenue=revenue
    )


# Add Food page
@app.route("/admin/add_food", methods=["GET"])
def add_food_page():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    return render_template("add_food.html")


# Manage Food page
@app.route("/admin/manage_food")
def manage_food():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM foods ORDER BY id DESC")
        foods = cursor.fetchall()
    finally:
        cursor.close()
        db.close()

    return render_template("manage_food.html", foods=foods)


# View Customer Orders page
@app.route("/admin/orders")
def admin_orders():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT orders.*, users.email
            FROM orders
            LEFT JOIN users ON orders.user_id = users.id
            ORDER BY orders.id DESC
        """)
        orders = cursor.fetchall()
    finally:
        cursor.close()
        db.close()

    return render_template("admin_orders.html", orders=orders)


# Run application
if __name__ == "__main__":
    app.run(debug=True)