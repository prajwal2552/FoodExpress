
from database import get_db_connection
from werkzeug.security import generate_password_hash
from getpass import getpass

admin_name = "FoodExpress Admin"
email = "admin@foodexpress.com"

password = getpass("Enter admin password: ")
confirm_password = getpass("Confirm admin password: ")

if password != confirm_password:
    print("Passwords do not match!")
    exit()

if len(password) < 8:
    print("Password must contain at least 8 characters.")
    exit()

password_hash = generate_password_hash(password)

connection = get_db_connection()
cursor = connection.cursor()

try:
    cursor.execute("""
        INSERT INTO admin (
            admin_name,
            email,
            password_hash
        )
        VALUES (%s, %s, %s)
    """, (admin_name, email, password_hash))

    connection.commit()

    print("Admin account created successfully!")
    print("Admin Email:", email)

except Exception as e:
    connection.rollback()
    print("Error:", e)

finally:
    cursor.close()
    connection.close()
