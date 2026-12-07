from database import get_db_connection
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
from getpass import getpass

password = getpass("Enter new password: ")
confirm = getpass("Confirm new password: ")

if password != confirm or len(password) < 8:
    print("Passwords must match and contain at least 8 characters.")
    exit()

password_hash = generate_password_hash(password)

connection = get_db_connection()

if connection is None:
    print("Database connection failed!")
    exit()

cursor = connection.cursor(dictionary=True)

try:
    cursor.execute(
        """
        UPDATE customer
        SET password_hash = %s
        WHERE customer_id = %s
        """,
        (password_hash, 13)
    )

    cursor.execute(
        "SELECT password_hash FROM customer WHERE customer_id = %s",
        (13,)
    )

    customer = cursor.fetchone()

    if customer and check_password_hash(
        customer["password_hash"], password
    ):
        connection.commit()
        print("Password updated successfully!")
        print("Password verification: True")
    else:
        connection.rollback()
        print("Password update failed!")

except Exception as e:
    connection.rollback()
    print("Error:", e)

finally:
    cursor.close()
    connection.close()