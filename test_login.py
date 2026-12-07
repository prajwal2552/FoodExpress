from database import get_db_connection
from werkzeug.security import check_password_hash
from getpass import getpass

email = input("Enter registered email: ").strip()
password = getpass("Enter password: ")

connection = get_db_connection()

if connection is None:
    print("Database connection failed")
    exit()

cursor = connection.cursor(dictionary=True)

cursor.execute("SELECT DATABASE() AS db")
print("Connected database:", cursor.fetchone()["db"])

cursor.execute(
    "SELECT * FROM customer WHERE email = %s",
    (email,)
)

customer = cursor.fetchone()

if customer:
    print("Customer found: YES")
    print("Customer ID:", customer["customer_id"])
    print("Hash length:", len(customer["password_hash"]))

    try:
        result = check_password_hash(
            customer["password_hash"], password
        )
        print("Password match:", result)
    except Exception as e:
        print("Verification error:", e)

else:
    print("Customer found: NO")

cursor.close()
connection.close()