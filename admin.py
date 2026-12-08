import streamlit as st
import sqlite3
import pandas as pd

st.title("Chatroom Message History")

conn = sqlite3.connect("chat.db")

messages = pd.read_sql_query(
    "SELECT * FROM messages ORDER BY id DESC",
    conn
)

st.dataframe(messages, use_container_width=True)

conn.close()
