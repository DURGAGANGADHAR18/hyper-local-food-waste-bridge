import streamlit as st
import pyodbc
import pandas as pd
from datetime import datetime

# DATABASE CONNECTION (UNCHANGED)

conn = pyodbc.connect(
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=FoodWastage;"
    "Trusted_Connection=yes;"
)

cursor = conn.cursor()

# AUTO EXPIRE FOOD

cursor.execute("""
UPDATE Food
SET status='Expired'
WHERE expiry_time < GETDATE()
AND status='Available'
""")
conn.commit()

st.title("🍱 Hyper Local Food Waste Bridge")

st.sidebar.title("Food Waste Management")

menu = [
    "Register Donor",
    "Donate Food",
    "Register Volunteer",
    "Collect Food",
    "Available Food",
    "Expired Food"
]

choice = st.sidebar.selectbox("Menu", menu)

# ---------------- DONOR REGISTRATION ----------------

if choice == "Register Donor":

    st.header("Donor Registration")

    name = st.text_input("Donor Name")
    phone = st.text_input("Phone")
    address = st.text_input("Address")

    if st.button("Register Donor"):
        try:
            conn.autocommit = False
            cursor.execute("BEGIN TRANSACTION")

            if name.strip() == "":
                cursor.execute("ROLLBACK TRANSACTION")
                st.error("Enter donor name")

            elif phone.strip() == "":
                cursor.execute("ROLLBACK TRANSACTION")
                st.error("Enter phone number")

            else:
                cursor.execute("SELECT * FROM Donor WHERE phone=?", phone)
                existing = cursor.fetchone()

                if existing:
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.warning("Donor already registered")

                else:
                    cursor.execute(
                        "INSERT INTO Donor (donor_name,phone,address) VALUES (?,?,?)",
                        name, phone, address
                    )

                    cursor.execute("COMMIT TRANSACTION")
                    conn.commit()

                    st.success("Donor Registered Successfully")

        except Exception as e:
            cursor.execute("ROLLBACK TRANSACTION")
            st.error(f"Error: {e}")

        finally:
            conn.autocommit = True

# ---------------- DONATE FOOD ----------------

elif choice == "Donate Food":

    st.header("Donate Food")

    donors = pd.read_sql("SELECT donor_id, donor_name FROM Donor", conn)

    if donors.empty:
        st.warning("No donors registered")

    else:

        donor_id = st.selectbox(
            "Select Donor",
            donors["donor_id"],
            format_func=lambda x:
            donors.loc[donors["donor_id"] == x, "donor_name"].values[0]
        )

        food_name = st.text_input("Food Name")
        quantity = st.text_input("Quantity")
        location = st.text_input("Pickup Location")
        expiry_time = st.datetime_input("Expiry Time")

        if st.button("Donate Food"):
            try:
                conn.autocommit = False
                cursor.execute("BEGIN TRANSACTION")

                if food_name.strip() == "":
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.error("Enter food name")

                elif quantity.strip() == "":
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.error("Enter quantity")

                elif location.strip() == "":
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.error("Enter location")

                elif expiry_time <= datetime.now():
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.error("Food already expired")

                else:
                    cursor.execute(
                        """
                        INSERT INTO Food
                        (donor_id,food_name,quantity,location,expiry_time,status)
                        OUTPUT INSERTED.food_id
                        VALUES (?,?,?,?,?,?)
                        """,
                        donor_id,
                        food_name,
                        quantity,
                        location,
                        expiry_time,
                        "Available"
                    )

                    food_id = cursor.fetchone()[0]

                    cursor.execute("COMMIT TRANSACTION")
                    conn.commit()

                    st.success(f"Food Donated Successfully. Food ID: {food_id}")

            except Exception as e:
                cursor.execute("ROLLBACK TRANSACTION")
                st.error(f"Error: {e}")

            finally:
                conn.autocommit = True

# ---------------- VOLUNTEER REGISTRATION ----------------

elif choice == "Register Volunteer":

    st.header("Volunteer Registration")

    name = st.text_input("Volunteer Name")
    phone = st.text_input("Phone")

    if st.button("Register Volunteer"):
        try:
            conn.autocommit = False
            cursor.execute("BEGIN TRANSACTION")

            if name.strip() == "":
                cursor.execute("ROLLBACK TRANSACTION")
                st.error("Enter volunteer name")

            elif phone.strip() == "":
                cursor.execute("ROLLBACK TRANSACTION")
                st.error("Enter phone number")

            else:
                cursor.execute("SELECT * FROM Volunteer WHERE phone=?", phone)
                existing = cursor.fetchone()

                if existing:
                    cursor.execute("ROLLBACK TRANSACTION")
                    st.warning("Volunteer already registered")

                else:
                    cursor.execute(
                        "INSERT INTO Volunteer (volunteer_name,phone) VALUES (?,?)",
                        name, phone
                    )

                    cursor.execute("COMMIT TRANSACTION")
                    conn.commit()

                    st.success("Volunteer Registered Successfully")

        except Exception as e:
            cursor.execute("ROLLBACK TRANSACTION")
            st.error(f"Error: {e}")

        finally:
            conn.autocommit = True

# ---------------- COLLECT FOOD ----------------

elif choice == "Collect Food":

    st.header("Collect Food")

    volunteers = pd.read_sql(
        "SELECT volunteer_id, volunteer_name FROM Volunteer",
        conn
    )

    foods = pd.read_sql(
        "SELECT food_id, food_name, location FROM Food WHERE status='Available'",
        conn
    )

    if foods.empty:
        st.warning("No food available")

    else:

        volunteer_id = st.selectbox(
            "Select Volunteer",
            volunteers["volunteer_id"],
            format_func=lambda x:
            volunteers.loc[
                volunteers["volunteer_id"] == x,
                "volunteer_name"
            ].values[0]
        )

        food_id = st.selectbox(
            "Select Food",
            foods["food_id"],
            format_func=lambda x:
            foods.loc[foods["food_id"] == x, "food_name"].values[0]
            + " - " +
            foods.loc[foods["food_id"] == x, "location"].values[0]
        )

        if st.button("Collect Food"):
            try:
                conn.autocommit = False
                cursor.execute("BEGIN TRANSACTION")

                cursor.execute(
                    """
                    SELECT expiry_time, status
                    FROM Food WITH (UPDLOCK, ROWLOCK)
                    WHERE food_id=?
                    """,
                    food_id
                )

                row = cursor.fetchone()

                if row:
                    expiry = row[0]
                    status = row[1]

                    if datetime.now() > expiry:
                        cursor.execute("ROLLBACK TRANSACTION")
                        st.error("Food Expired")

                    elif status == "Collected":
                        cursor.execute("ROLLBACK TRANSACTION")
                        st.warning("Food Already Collected")

                    else:
                        cursor.execute(
                            """
                            UPDATE Food
                            SET status='Collected',
                                collected_by=?,
                                food_given_time=GETDATE()
                            WHERE food_id=?
                            """,
                            volunteer_id,
                            food_id
                        )

                        cursor.execute("COMMIT TRANSACTION")
                        conn.commit()

                        st.success("Food Collected Successfully")

            except Exception as e:
                cursor.execute("ROLLBACK TRANSACTION")
                st.error(f"Error: {e}")

            finally:
                conn.autocommit = True

# ---------------- AVAILABLE FOOD ----------------

elif choice == "Available Food":

    st.header("Available Food")

    df = pd.read_sql(
        """
        SELECT
        F.food_id,
        D.donor_name,
        F.food_name,
        F.quantity,
        F.location,
        F.expiry_time
        FROM Food F
        JOIN Donor D ON F.donor_id=D.donor_id
        WHERE F.status='Available'
        """,
        conn
    )

    st.dataframe(df)

# ---------------- EXPIRED FOOD ----------------

elif choice == "Expired Food":

    st.header("Expired Food")

    df = pd.read_sql(
        """
        SELECT
        F.food_id,
        D.donor_name,
        F.food_name,
        F.quantity,
        F.location,
        F.expiry_time
        FROM Food F
        JOIN Donor D ON F.donor_id=D.donor_id
        WHERE F.status='Expired'
        """,
        conn
    )

    st.dataframe(df)