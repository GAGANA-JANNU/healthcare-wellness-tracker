import streamlit as st
import pandas as pd
from datetime import date
import plotly.express as px

from database import init_db, get_connection, register_user, login_user

st.set_page_config(
    page_title="Smart Family Wellness Tracker",
    page_icon="🩺",
    layout="wide"
)

init_db()


# ---------------- DATABASE HELPERS ----------------
def fetch(query, params=()):
    conn = get_connection()
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def run(query, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    conn.commit()
    conn.close()


# ---------------- SESSION ----------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "role" not in st.session_state:
    st.session_state.role = ""


def logout():
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.role = ""
    st.rerun()


# ---------------- LOGIN PAGE ----------------
if not st.session_state.logged_in:
    st.title("🔐 Smart Family Medication & Wellness Tracker")
    st.caption("Login or register to continue")

    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        st.subheader("Login")

        username = st.text_input("Username", key="login_user")
        password = st.text_input("Password", type="password", key="login_pass")

        if st.button("Login"):
            user = login_user(username, password)

            if user:
                st.session_state.logged_in = True
                st.session_state.username = user[0]
                st.session_state.role = user[1]
                st.success("Login successful")
                st.rerun()
            else:
                st.error("Invalid username or password")

    with tab2:
        st.subheader("Create Account")

        new_username = st.text_input("Create Username", key="reg_user")
        new_password = st.text_input("Create Password", type="password", key="reg_pass")
        role = st.selectbox("Select Role", ["Patient", "Doctor", "Caregiver"])

        if st.button("Register"):
            if new_username.strip() == "" or new_password.strip() == "":
                st.warning("Please enter username and password")
            else:
                success = register_user(new_username, new_password, role)

                if success:
                    st.success("Account created successfully. Now login.")
                else:
                    st.error("Username already exists")

    st.stop()


# ---------------- MAIN APP ----------------
st.title("🩺 Smart Family Medication & Wellness Tracker")
st.caption("Health Score | Family Mode | Mood & Symptom Tracking | Emergency Card")

st.sidebar.success(f"User: {st.session_state.username}")
st.sidebar.info(f"Role: {st.session_state.role}")

menu = st.sidebar.radio(
    "Menu",
    [
        "Dashboard",
        "Family Members",
        "Medication Tracker",
        "Daily Wellness Log",
        "Reports",
        "Emergency Card",
        "Settings"
    ]
)

if st.sidebar.button("Logout"):
    logout()


# ---------------- CURRENT USER DATA ----------------
current_user = st.session_state.username

members = fetch(
    "SELECT * FROM members WHERE username=?",
    (current_user,)
)

member_names = members["name"].tolist() if not members.empty else []


# ---------------- DASHBOARD ----------------
if menu == "Dashboard":
    st.subheader("🏠 Smart Health Dashboard")

    if not member_names:
        st.warning("Please add a family member first.")
    else:
        selected = st.selectbox("Select Family Member", member_names)

        meds = fetch(
            "SELECT * FROM medications WHERE username=? AND member_name=?",
            (current_user, selected)
        )

        logs = fetch(
            "SELECT * FROM daily_logs WHERE username=? AND member_name=? ORDER BY log_date DESC",
            (current_user, selected)
        )

        total_meds = len(meds)
        taken = len(meds[meds["status"] == "Taken"]) if not meds.empty else 0
        missed = len(meds[meds["status"] == "Missed"]) if not meds.empty else 0

        med_score = (taken / total_meds) * 40 if total_meds > 0 else 0

        if not logs.empty:
            latest = logs.iloc[0]
            water_score = min(latest["water_taken"] / 8, 1) * 20
            sleep_score = min(latest["sleep_hours"] / 8, 1) * 20
            steps_score = min(latest["steps_walked"] / 8000, 1) * 20
        else:
            water_score = 0
            sleep_score = 0
            steps_score = 0

        health_score = round(med_score + water_score + sleep_score + steps_score, 1)

        if health_score >= 85:
            health_status = "Excellent"
        elif health_score >= 65:
            health_status = "Good"
        elif health_score >= 40:
            health_status = "Needs Attention"
        else:
            health_status = "Critical"

        if missed >= 2:
            risk = "High Risk"
        elif missed == 1:
            risk = "Medium Risk"
        else:
            risk = "Low Risk"

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Health Score", f"{health_score}/100")
        c2.metric("Health Status", health_status)
        c3.metric("Missed Doses", missed)
        c4.metric("Risk Level", risk)

        st.progress(int(health_score))

        st.write("### Quick Insights")

        if not logs.empty:
            st.info(f"Latest Mood: {latest['mood']} | Symptom: {latest['symptom']}")

            if latest["water_taken"] < 6:
                st.warning("Water intake is low. Increase hydration.")
            if latest["sleep_hours"] < 6:
                st.warning("Sleep is low. Proper rest is recommended.")
            if latest["steps_walked"] < 4000:
                st.warning("Steps are low. Try light walking.")
            if latest["symptom"] != "None":
                st.info(f"Symptom recorded: {latest['symptom']}. Monitor if it continues.")
        else:
            st.info("No wellness logs added yet.")

        if missed > 0:
            st.error("Caregiver Alert: Medicine missed. Please check medication schedule.")
        else:
            st.success("No missed medicine alerts.")


# ---------------- FAMILY MEMBERS ----------------
elif menu == "Family Members":
    st.subheader("👨‍👩‍👧 Family Member Management")

    with st.form("member_form"):
        name = st.text_input("Name")
        age = st.number_input("Age", min_value=1, max_value=120, value=20)
        blood_group = st.selectbox(
            "Blood Group",
            ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
        )
        allergies = st.text_input("Allergies")
        emergency_contact = st.text_input("Emergency Contact")

        submit = st.form_submit_button("Add Member")

        if submit:
            if name.strip() == "":
                st.warning("Please enter member name")
            else:
                run(
                    """
                    INSERT INTO members 
                    (username, name, age, blood_group, allergies, emergency_contact) 
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (current_user, name, age, blood_group, allergies, emergency_contact)
                )
                st.success("Family member added successfully.")
                st.rerun()

    st.write("### Existing Family Members")
    data = fetch(
        "SELECT id, name, age, blood_group, allergies, emergency_contact FROM members WHERE username=?",
        (current_user,)
    )

    if not data.empty:
        st.dataframe(data, use_container_width=True)

        delete_id = st.selectbox("Select Member ID to Delete", data["id"].tolist())

        if st.button("Delete Selected Member"):
            member_row = data[data["id"] == delete_id].iloc[0]
            member_name = member_row["name"]

            run(
                "DELETE FROM members WHERE username=? AND id=?",
                (current_user, delete_id)
            )
            run(
                "DELETE FROM medications WHERE username=? AND member_name=?",
                (current_user, member_name)
            )
            run(
                "DELETE FROM daily_logs WHERE username=? AND member_name=?",
                (current_user, member_name)
            )

            st.success("Member and related data deleted.")
            st.rerun()
    else:
        st.info("No family members added yet.")


# ---------------- MEDICATION TRACKER ----------------
elif menu == "Medication Tracker":
    st.subheader("💊 Medication Adherence Monitoring")

    if not member_names:
        st.warning("Add a family member first.")
    else:
        member = st.selectbox("Select Member", member_names)

        with st.form("med_form"):
            med = st.text_input("Medicine Name")
            dosage = st.text_input("Dosage Example: 500mg")
            timing = st.selectbox("Timing", ["Morning", "Afternoon", "Evening", "Night"])
            med_date = st.date_input("Date", value=date.today())

            submit = st.form_submit_button("Add Medicine")

            if submit:
                if med.strip() == "" or dosage.strip() == "":
                    st.warning("Please enter medicine name and dosage")
                else:
                    run(
                        """
                        INSERT INTO medications 
                        (username, member_name, med_name, dosage, timing, status, date) 
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (current_user, member, med, dosage, timing, "Pending", str(med_date))
                    )
                    st.success("Medicine added successfully.")
                    st.rerun()

        meds = fetch(
            """
            SELECT id, member_name, med_name, dosage, timing, status, date 
            FROM medications 
            WHERE username=? AND member_name=? 
            ORDER BY date DESC, id DESC
            """,
            (current_user, member)
        )

        if not meds.empty:
            st.dataframe(meds, use_container_width=True)

            selected_id = st.selectbox("Select Medicine ID", meds["id"].tolist())

            col1, col2, col3 = st.columns(3)

            if col1.button("Mark Taken"):
                run(
                    "UPDATE medications SET status='Taken' WHERE username=? AND id=?",
                    (current_user, selected_id)
                )
                st.success("Marked as Taken")
                st.rerun()

            if col2.button("Mark Missed"):
                run(
                    "UPDATE medications SET status='Missed' WHERE username=? AND id=?",
                    (current_user, selected_id)
                )
                st.error("Marked as Missed")
                st.rerun()

            if col3.button("Delete Medicine"):
                run(
                    "DELETE FROM medications WHERE username=? AND id=?",
                    (current_user, selected_id)
                )
                st.success("Medicine deleted")
                st.rerun()
        else:
            st.info("No medicines added for this member.")


# ---------------- DAILY WELLNESS LOG ----------------
elif menu == "Daily Wellness Log":
    st.subheader("😊 Mood + Symptom Wellness Log")

    if not member_names:
        st.warning("Add a family member first.")
    else:
        member = st.selectbox("Select Member", member_names)

        with st.form("log_form"):
            log_date = st.date_input("Date", value=date.today())
            water = st.number_input("Water Intake Glasses", min_value=0, max_value=20, value=6)
            sleep = st.number_input("Sleep Hours", min_value=0.0, max_value=24.0, value=7.0, step=0.5)
            steps = st.number_input("Steps Walked", min_value=0, max_value=50000, value=3000)
            mood = st.selectbox("Mood", ["Happy", "Okay", "Tired", "Stressed", "Sad"])
            symptom = st.selectbox(
                "Symptom",
                ["None", "Headache", "Fever", "Cough", "Body Pain", "Throat Pain", "Drowsiness"]
            )
            notes = st.text_area("Notes")

            submit = st.form_submit_button("Save Log")

            if submit:
                run(
                    """
                    INSERT INTO daily_logs 
                    (username, member_name, log_date, water_taken, sleep_hours, steps_walked, mood, symptom, notes) 
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (current_user, member, str(log_date), water, sleep, steps, mood, symptom, notes)
                )
                st.success("Daily wellness log saved.")
                st.rerun()

        logs = fetch(
            """
            SELECT id, member_name, log_date, water_taken, sleep_hours, steps_walked, mood, symptom, notes 
            FROM daily_logs 
            WHERE username=? AND member_name=? 
            ORDER BY log_date DESC, id DESC
            """,
            (current_user, member)
        )

        if not logs.empty:
            st.dataframe(logs, use_container_width=True)

            log_id = st.selectbox("Select Log ID to Delete", logs["id"].tolist())

            if st.button("Delete Selected Log"):
                run(
                    "DELETE FROM daily_logs WHERE username=? AND id=?",
                    (current_user, log_id)
                )
                st.success("Log deleted")
                st.rerun()
        else:
            st.info("No daily logs added yet.")


# ---------------- REPORTS ----------------
elif menu == "Reports":
    st.subheader("📊 Health Reports and Visualization")

    if not member_names:
        st.warning("Add a family member first.")
    else:
        member = st.selectbox("Select Member", member_names)

        meds = fetch(
            "SELECT * FROM medications WHERE username=? AND member_name=?",
            (current_user, member)
        )

        logs = fetch(
            "SELECT * FROM daily_logs WHERE username=? AND member_name=? ORDER BY log_date",
            (current_user, member)
        )

        if meds.empty and logs.empty:
            st.info("No data available for reports.")
        else:
            if not meds.empty:
                st.write("### Medication Status Chart")
                status_count = meds["status"].value_counts().reset_index()
                status_count.columns = ["Status", "Count"]

                fig = px.pie(
                    status_count,
                    names="Status",
                    values="Count",
                    title="Medication Adherence Status"
                )
                st.plotly_chart(fig, use_container_width=True)

            if not logs.empty:
                st.write("### Wellness Charts")

                fig1 = px.line(
                    logs,
                    x="log_date",
                    y="water_taken",
                    title="Water Intake Tracking"
                )
                st.plotly_chart(fig1, use_container_width=True)

                fig2 = px.line(
                    logs,
                    x="log_date",
                    y="sleep_hours",
                    title="Sleep Tracking"
                )
                st.plotly_chart(fig2, use_container_width=True)

                fig3 = px.bar(
                    logs,
                    x="log_date",
                    y="steps_walked",
                    title="Steps Tracking"
                )
                st.plotly_chart(fig3, use_container_width=True)

                st.write("### AI-like Health Insights")

                latest = logs.iloc[-1]

                if latest["sleep_hours"] < 6:
                    st.warning("Low sleep detected. Rest is recommended.")

                if latest["water_taken"] < 6:
                    st.warning("Water intake is low. Increase hydration.")

                if latest["steps_walked"] < 4000:
                    st.warning("Physical activity is low. Try light walking.")

                if latest["symptom"] != "None":
                    st.info(f"Symptom observed: {latest['symptom']}. Monitor if it continues.")

                if latest["mood"] in ["Tired", "Stressed", "Sad"]:
                    st.info("Mood pattern needs attention. Try rest, hydration, and relaxation.")


# ---------------- EMERGENCY CARD ----------------
elif menu == "Emergency Card":
    st.subheader("🚨 Emergency Health Card")

    if not member_names:
        st.warning("Add a family member first.")
    else:
        member = st.selectbox("Select Member", member_names)

        info = fetch(
            "SELECT * FROM members WHERE username=? AND name=?",
            (current_user, member)
        )

        meds = fetch(
            """
            SELECT med_name, dosage, timing, status 
            FROM medications 
            WHERE username=? AND member_name=?
            """,
            (current_user, member)
        )

        if not info.empty:
            row = info.iloc[0]

            st.success("Emergency Health Summary")

            c1, c2 = st.columns(2)

            with c1:
                st.write(f"**Name:** {row['name']}")
                st.write(f"**Age:** {row['age']}")
                st.write(f"**Blood Group:** {row['blood_group']}")

            with c2:
                st.write(f"**Allergies:** {row['allergies']}")
                st.write(f"**Emergency Contact:** {row['emergency_contact']}")

            st.write("### Current Medicines")

            if not meds.empty:
                st.dataframe(meds, use_container_width=True)
            else:
                st.info("No medicines added.")

            st.warning("This card helps doctors or caregivers during emergency situations.")


# ---------------- SETTINGS ----------------
elif menu == "Settings":
    st.subheader("⚙️ Settings")

    st.write("### Delete My Health Data")
    st.warning("This deletes only your health records. Your login account will remain.")

    confirm = st.checkbox("I confirm that I want to delete my health data")

    if confirm:
        if st.button("Delete My Data"):
            run("DELETE FROM members WHERE username=?", (current_user,))
            run("DELETE FROM medications WHERE username=?", (current_user,))
            run("DELETE FROM daily_logs WHERE username=?", (current_user,))

            st.success("Your health data has been deleted.")
            st.rerun()

    st.divider()

    st.write("### Delete Everything Including Account")
    st.error("This will delete your account and all your project data.")

    confirm_all = st.checkbox("I confirm that I want to delete my account permanently")

    if confirm_all:
        if st.button("Delete My Account"):
            run("DELETE FROM members WHERE username=?", (current_user,))
            run("DELETE FROM medications WHERE username=?", (current_user,))
            run("DELETE FROM daily_logs WHERE username=?", (current_user,))
            run("DELETE FROM users WHERE username=?", (current_user,))

            st.success("Account deleted.")
            logout()