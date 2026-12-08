import streamlit as st
import sqlite3
import uuid
import time
import os
from contextlib import contextmanager
from datetime import datetime

# ---------------------------------
# APPLICATION CONFIGURATION
# ---------------------------------

st.set_page_config(
    page_title="Multi-User Chat",
    page_icon="💬",
    layout="wide"
)

DB_PATH = os.getenv("CHAT_DB_PATH", "chat.db")

ONLINE_TIMEOUT = 20
MAX_MESSAGES = 100
MAX_MESSAGE_LENGTH = 1000


# ---------------------------------
# DATABASE CONNECTION
# ---------------------------------

@contextmanager
def database():
    conn = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    conn.execute("PRAGMA busy_timeout = 10000")

    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


@st.cache_resource
def initialize_database():

    with database() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                session_id TEXT NOT NULL,
                message TEXT NOT NULL,
                timestamp REAL NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                session_id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                last_seen REAL NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_timestamp
            ON messages(timestamp)
        """)

    return True


initialize_database()


# ---------------------------------
# USER PRESENCE MANAGEMENT
# ---------------------------------

def update_presence(session_id, username):

    now = time.time()

    with database() as conn:

        conn.execute("""
            INSERT INTO users (
                session_id,
                username,
                last_seen
            )
            VALUES (?, ?, ?)

            ON CONFLICT(session_id)
            DO UPDATE SET
                username = excluded.username,
                last_seen = excluded.last_seen
        """, (session_id, username, now))

        # Remove inactive users
        conn.execute("""
            DELETE FROM users
            WHERE last_seen < ?
        """, (now - ONLINE_TIMEOUT,))


def remove_user(session_id):

    with database() as conn:

        conn.execute("""
            DELETE FROM users
            WHERE session_id = ?
        """, (session_id,))


def get_online_users():

    now = time.time()

    with database() as conn:

        conn.execute("""
            DELETE FROM users
            WHERE last_seen < ?
        """, (now - ONLINE_TIMEOUT,))

        users = conn.execute("""
            SELECT username
            FROM users
            ORDER BY username
        """).fetchall()

    return [user[0] for user in users]


# ---------------------------------
# MESSAGE MANAGEMENT
# ---------------------------------

def send_message(username, session_id, message):

    message = message.strip()

    if not message:
        return

    if len(message) > MAX_MESSAGE_LENGTH:
        return

    with database() as conn:

        conn.execute("""
            INSERT INTO messages (
                username,
                session_id,
                message,
                timestamp
            )
            VALUES (?, ?, ?, ?)
        """, (
            username,
            session_id,
            message,
            time.time()
        ))


def get_messages():

    with database() as conn:

        messages = conn.execute("""
            SELECT username, session_id, message, timestamp
            FROM messages
            ORDER BY id DESC
            LIMIT ?
        """, (MAX_MESSAGES,)).fetchall()

    return list(reversed(messages))


# ---------------------------------
# SESSION INITIALIZATION
# ---------------------------------

if "joined" not in st.session_state:
    st.session_state.joined = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex


# ---------------------------------
# APPLICATION HEADER
# ---------------------------------

st.title("💬 Multi-User Chat Room")

st.caption(
    "Real-time group messaging powered by Python and Streamlit"
)

st.divider()


# ---------------------------------
# LOGIN SCREEN
# ---------------------------------

if not st.session_state.joined:

    st.subheader("👋 Join the Chat")

    with st.form("login_form"):

        username = st.text_input(
            "Enter your username",
            max_chars=24,
            placeholder="Example: Alice"
        )

        join_button = st.form_submit_button(
            "Join Chat",
            use_container_width=True
        )

        if join_button:

            username = username.strip()

            if not username:
                st.error("Please enter a username.")

            elif any(ord(c) < 32 for c in username):
                st.error("Username contains invalid characters.")

            else:
                st.session_state.username = username
                st.session_state.joined = True

                update_presence(
                    st.session_state.session_id,
                    username
                )

                st.rerun()


# ---------------------------------
# CHAT INTERFACE
# ---------------------------------

else:

    username = st.session_state.username
    session_id = st.session_state.session_id

    st.success(f"Welcome, {username}!")

    # Refresh chat automatically every 2 seconds

    @st.fragment(run_every=2)
    def chat_room():

        update_presence(session_id, username)

        # Two-column layout
        chat_column, users_column = st.columns(
            [3, 1]
        )

        # -------------------------
        # CHAT MESSAGES
        # -------------------------

        with chat_column:

            st.subheader("💬 Messages")

            messages = get_messages()

            if not messages:

                st.info(
                    "No messages yet. Start the conversation!"
                )

            else:

                for sender, sender_id, message, timestamp in messages:

                    with st.chat_message("user"):

                        if sender_id == session_id:
                            st.write(f"**{sender} (You)**")
                        else:
                            st.write(f"**{sender}**")

                        st.write(message)

                        formatted_time = datetime.fromtimestamp(
                            timestamp
                        ).strftime("%H:%M:%S")

                        st.caption(formatted_time)

            # -------------------------
            # MESSAGE INPUT
            # -------------------------

            with st.form("message_form", clear_on_submit=True):

                new_message = st.text_input(
                    "Your message",
                    max_chars=MAX_MESSAGE_LENGTH,
                    placeholder="Type your message..."
                )

                send_button = st.form_submit_button(
                    "Send Message",
                    use_container_width=True
                )

                if send_button:

                    if new_message.strip():

                        send_message(
                            username,
                            session_id,
                            new_message
                        )

                        st.rerun()

        # -------------------------
        # ONLINE USERS
        # -------------------------

        with users_column:

            st.subheader("🟢 Online Users")

            online_users = get_online_users()

            st.metric(
                "Connected users",
                len(online_users)
            )

            for user in online_users:

                if user == username:
                    st.write(f"🟢 **{user} (You)**")
                else:
                    st.write(f"🟢 {user}")

            st.divider()

            if st.button(
                "🚪 Leave Chat",
                use_container_width=True
            ):

                remove_user(session_id)

                st.session_state.joined = False
                st.session_state.username = ""
                st.rerun()


    # Display chat
    chat_room()
