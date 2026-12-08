
import streamlit as st
import sqlite3
import pandas as pd
import hashlib
import hmac

st.set_page_config(
    page_title="Admin Dashboard",
    page_icon="🔐",
    layout="wide"
)

st.title("🔐 Chatroom Admin Dashboard")

# Initialize login state
if "admin_logged_in" not in st.session_state:
    st.session_state.admin_logged_in = False

# Admin login
if not st.session_state.admin_logged_in:

    st.subheader("Admin Login")

    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if st.button("Login"):

        correct_username = st.secrets["admin"]["username"]
        correct_password = st.secrets["admin"]["password"]

        if (
            hmac.compare_digest(username, correct_username)
            and hmac.compare_digest(password, correct_password)
        ):
            st.session_state.admin_logged_in = True
            st.rerun()
        else:
            st.error("Invalid username or password")

    st.stop()

# Admin dashboard
st.success("Welcome, Admin!")

if st.button("Logout"):
    st.session_state.admin_logged_in = False
    st.rerun()

st.divider()

# Connect to SQLite
conn = sqlite3.connect("chat.db")

# Get available tables
tables = pd.read_sql_query(
    "SELECT name FROM sqlite_master WHERE type='table'",
    conn
)

st.subheader("Database Tables")
st.dataframe(tables, use_container_width=True)

# Load messages
if "messages" in tables["name"].values:

    messages = pd.read_sql_query(
        "SELECT * FROM messages ORDER BY id DESC",
        conn
    )

    # Dashboard statistics
    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total Messages", len(messages))

    with col2:
        if "username" in messages.columns:
            st.metric(
                "Total Users",
                messages["username"].nunique()
            )

    st.divider()

    st.subheader("All Chat Messages")

    # Search
    search = st.text_input("Search messages or usernames")

    if search:
        mask = messages.astype(str).apply(
            lambda col: col.str.contains(
                search, case=False, na=False
            )
        ).any(axis=1)

        messages = messages[mask]

    st.dataframe(
        messages,
        use_container_width=True,
        height=500
    )

    # Download messages
    csv = messages.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Messages CSV",
        csv,
        "chat_messages.csv",
        "text/csv"
    )

else:
    st.warning("Messages table not found in database.")

conn.close()
