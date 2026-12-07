# 🍽️ FoodExpress

### Online Food Ordering and Delivery Management System

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?logo=flask) ![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white) ![HTML](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white) ![CSS](https://img.shields.io/badge/CSS3-1572B6?logo=css3&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)

## 📖 Overview

FoodExpress is a full-stack web application developed as a B.Tech Database Management Systems (DBMS) mini project. It simplifies food ordering, restaurant menu management, payment recording, order tracking and delivery agent assignment through a centralized relational database.

The application uses Python Flask for backend operations, MySQL for persistent data storage, and HTML, CSS and JavaScript for the frontend.

## ✨ Features

### Customer module
- Customer registration and login
- Browse restaurant menus and food items
- Shopping cart and checkout
- Place orders and view order history
- Track order and delivery status

### Administrator module
- Admin authentication and dashboard
- Food item management
- Order status management
- Payment confirmation
- Automatic assignment of available delivery agents
- Delivery agent availability management
- Revenue, restaurant sales and delivery performance reports

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Database connectivity | MySQL Connector/Python |
| Password hashing | Werkzeug |
| Environment configuration | python-dotenv |
| Development tools | VS Code, MySQL Workbench |
| Version control | Git, GitHub |

## 🏗️ System Architecture

```mermaid
flowchart TD
    C[Customer] --> UI[Web Interface]
    A[Administrator] --> UI
    UI --> F[Flask Backend]
    F --> DB[(MySQL Database)]
    DB --> F
    F --> R[Analytical Reports]
```

## 🗄️ Database Design

Database name: `food_ordering_db`

### Core entities

| Entity | Purpose |
|---|---|
| customer | Customer accounts and contact information |
| restaurant | Restaurant information |
| food_item | Menu items, prices and availability |
| orders | Customer orders and order status |
| order_details | Individual food items and quantities in an order |
| payment | Payment amount, method and status |
| delivery_agent | Delivery personnel and availability |
| delivery | Delivery assignments and tracking timestamps |
| admin | Administrator accounts |

### Entity relationships

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDERS : places
    RESTAURANT ||--o{ ORDERS : receives
    RESTAURANT ||--o{ FOOD_ITEM : offers
    ORDERS ||--o{ ORDER_DETAILS : contains
    FOOD_ITEM ||--o{ ORDER_DETAILS : appears_in
    ORDERS ||--o| PAYMENT : has
    ORDERS ||--o| DELIVERY : requires
    DELIVERY_AGENT ||--o{ DELIVERY : handles
```

The diagram represents the core logical relationships; refer to the MySQL schema for exact constraints and optionality.

## 📚 DBMS Concepts Demonstrated

- Relational database design and ER modeling
- Primary keys, foreign keys and integrity constraints
- CRUD operations: INSERT, SELECT, UPDATE and DELETE
- INNER JOIN, LEFT JOIN and RIGHT JOIN
- Aggregate functions: COUNT, SUM, AVG, MIN and MAX
- GROUP BY, HAVING and subqueries
- SQL views and transaction commits
- Normalization principles (1NF, 2NF and 3NF)

### Database views

- `order_summary`
- `v_customer_order_summary`
- `v_agent_performance`

## 📊 Analytical Reports

| Report | Description |
|---|---|
| Revenue Report | Successful payments, total revenue, average, highest and lowest payment |
| Restaurant Sales Report | Restaurant-wise orders, delivered and cancelled orders, revenue and average payment |
| Delivery Agent Performance Report | Agent availability, total deliveries, completed and active deliveries, average delivery time when timestamps are available |

## 📁 Project Structure

```text
FoodExpress/
├── app.py
├── database.py
├── create_admin.py
├── reset_password.py
├── test_login.py
├── requirements.txt
├── .gitignore
├── README.md
├── static/
│   ├── css/
│   │   └── style.css
│   ├── images/
│   └── js/
└── templates/
    ├── index.html
    ├── register.html
    ├── login.html
    ├── dashboard.html
    ├── menu.html
    ├── cart.html
    ├── checkout.html
    ├── order_success.html
    ├── my_orders.html
    ├── admin_login.html
    ├── admin_dashboard.html
    ├── admin_orders.html
    ├── admin_food_items.html
    ├── admin_revenue.html
    ├── admin_restaurant_sales.html
    └── admin_delivery_report.html
```

## 🚀 Installation and Setup

### Prerequisites

- Python 3 (developed using Python 3.12)
- MySQL Server
- Git
- MySQL Workbench (optional)

### 1. Clone the repository

```bash
git clone https://github.com/prajwal2552/FoodExpress.git
cd FoodExpress
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate on Windows Command Prompt:

```cmd
venv\Scripts\activate
```

On macOS/Linux:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up the MySQL database

Create the database if it does not exist:

```sql
CREATE DATABASE IF NOT EXISTS food_ordering_db;
```

Import a compatible FoodExpress database schema, including its tables, constraints and views, using MySQL Workbench. A sanitized schema/setup script is not currently included in the public repository; it must be obtained separately before the application can run on a fresh installation. Add suitable demonstration restaurant, menu and delivery agent records as needed.

### 5. Configure environment variables

Create a local `.env` file in the project root:

```dotenv
DB_HOST=localhost
DB_USER=your_mysql_user
DB_PASSWORD=your_mysql_password
DB_NAME=food_ordering_db
```

Replace the placeholders with your own MySQL credentials. Prefer a dedicated database user with only the required permissions.

### 6. Create an administrator account

```bash
python create_admin.py
```

Enter and confirm a strong password when prompted. The admin creation script uses `admin@foodexpress.com` as the administrator email. Run this only when the account does not already exist.

### 7. Start the application

```bash
python app.py
```

Open http://127.0.0.1:5000/ in your browser.

## 🔄 Application Workflow

1. Customer registers and logs in.
2. Customer browses food items, adds items to the cart and places an order.
3. Administrator manages order status and payment confirmation.
4. The system assigns an available delivery agent when applicable.
5. Delivery status is updated, and agent availability is managed for subsequent orders.
6. Administrators monitor performance using analytical reports.

## 🔐 Security and Privacy

- Password hashing using Werkzeug.
- Database credentials configured through environment variables.
- Local secrets, virtual environments and SQL backups excluded using `.gitignore`.
- Never commit real customer records, password hashes, secret keys or database credentials.
- The Flask development server is intended for local testing, not public production deployment.

## 🔮 Future Enhancements

- Live cloud deployment with a production WSGI server and hosted MySQL database
- Sanitized database initialization script
- Real payment gateway integration
- GPS-based delivery tracking
- Restaurant-specific dashboards
- Customer ratings and reviews
- Email and SMS notifications
- Automated integration and security testing

## 👨‍💻 Author

**Prajwal** — B.Tech DBMS Mini Project

GitHub: [prajwal2552](https://github.com/prajwal2552)

---

Developed for educational purposes to demonstrate the practical integration of database management concepts with full-stack web development.
