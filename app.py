
import sqlite3
import uuid
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# 1. Page settings
st.set_page_config(
    page_title="SmartSpend AI",
    page_icon="💰",
    layout="wide"
)

DB_PATH = Path(__file__).parent / "smartspend.db"

EXPENSE_CATEGORIES = [
    "Food", "Travel", "Education", "Shopping",
    "Bills", "Health", "Entertainment", "Other"
]

INCOME_CATEGORIES = [
    "Salary", "Pocket Money", "Business", "Other"
]

# This separates browser sessions in the demo.
# It is not a login or security system.
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

SESSION_ID = st.session_state.session_id


# 2. Database functions
def connect_db():
    return sqlite3.connect(DB_PATH)


def setup_database():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                entry_date TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                note TEXT
            )
        """)


def add_transaction(entry_date, entry_type, category, amount, note):
    with connect_db() as conn:
        conn.execute("""
            INSERT INTO transactions
            (session_id, entry_date, entry_type, category, amount, note)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            SESSION_ID,
            str(entry_date),
            entry_type,
            category,
            float(amount),
            note.strip()
        ))


def get_transactions():
    with connect_db() as conn:
        df = pd.read_sql_query("""
            SELECT id, entry_date, entry_type, category, amount, note
            FROM transactions
            WHERE session_id = ?
            ORDER BY entry_date DESC, id DESC
        """, conn, params=(SESSION_ID,))

    if not df.empty:
        df["entry_date"] = pd.to_datetime(
            df["entry_date"], errors="coerce"
        ).dt.date

    return df


def remove_transaction(transaction_id):
    with connect_db() as conn:
        conn.execute("""
            DELETE FROM transactions
            WHERE id = ? AND session_id = ?
        """, (int(transaction_id), SESSION_ID))


setup_database()


# 3. Rule-based spending insights
def spending_insights(df):
    if df.empty:
        return ["Add transactions to see your spending insights."]

    expenses = df[df["entry_type"] == "Expense"]
    income = df[df["entry_type"] == "Income"]

    total_income = income["amount"].sum()
    total_expenses = expenses["amount"].sum()
    balance = total_income - total_expenses

    messages = []

    if total_income > 0:
        rate = balance / total_income * 100

        if balance >= 0:
            messages.append(
                f"Your recorded balance is ₹{balance:,.2f}. "
                f"Your savings rate is {rate:.1f}%."
            )
        else:
            messages.append(
                "Your recorded expenses exceed your income. "
                "Review your spending and budget."
            )
    else:
        messages.append(
            "Record your income to calculate your savings rate."
        )

    if not expenses.empty and total_expenses > 0:
        totals = expenses.groupby("category")["amount"].sum()
        category = totals.idxmax()
        amount = totals.max()
        share = amount / total_expenses * 100

        messages.append(
            f"Your highest-spending category is {category}: "
            f"₹{amount:,.2f}, or {share:.1f}% of expenses."
        )

        if share >= 40:
            messages.append(
                f"Consider reviewing your {category.lower()} budget."
            )

    messages.append(
        "Tip: compare your spending over several months "
        "before changing your budget."
    )

    return messages


# 4. Navigation
st.sidebar.title("💰 SmartSpend AI")

page = st.sidebar.radio(
    "Choose a page",
    ["Dashboard", "Add Transaction", "Records", "Import / Export"]
)

st.sidebar.caption("Personal finance analytics demo")

# 5. Dashboard
if page == "Dashboard":
    st.title("💰 SmartSpend AI")
    st.write("Track spending. Understand your money.")

    df = get_transactions()

    if df.empty:
        st.info("No transactions yet. Add one to get started.")
    else:
        income_total = df.loc[
            df["entry_type"] == "Income", "amount"
        ].sum()

        expense_total = df.loc[
            df["entry_type"] == "Expense", "amount"
        ].sum()

        balance = income_total - expense_total

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Income", f"₹{income_total:,.2f}")
        col2.metric("Total Expenses", f"₹{expense_total:,.2f}")
        col3.metric("Balance", f"₹{balance:,.2f}")

        expenses = df[df["entry_type"] == "Expense"]

        if not expenses.empty:
            st.subheader("Expenses by Category")

            category_data = (
                expenses.groupby("category", as_index=False)["amount"]
                .sum()
                .sort_values("amount", ascending=False)
            )

            fig = px.pie(
                category_data,
                names="category",
                values="amount",
                hole=0.4,
                title="Where your money goes"
            )
            st.plotly_chart(fig, use_container_width=True)

            st.subheader("Monthly Spending")

            monthly = expenses.copy()
            monthly["month"] = pd.to_datetime(
                monthly["entry_date"]
            ).dt.to_period("M").astype(str)

            monthly_data = (
                monthly.groupby("month", as_index=False)["amount"]
                .sum()
            )

            fig2 = px.bar(
                monthly_data,
                x="month",
                y="amount",
                title="Expenses by Month",
                labels={
                    "month": "Month",
                    "amount": "Expenses (₹)"
                }
            )
            st.plotly_chart(fig2, use_container_width=True)

        st.subheader("Smart Spending Insights")

        for message in spending_insights(df):
            st.write("💡", message)


# 6. Add a transaction
elif page == "Add Transaction":
    st.title("➕ Add a Transaction")

    with st.form("add_transaction_form", clear_on_submit=True):
        entry_type = st.selectbox(
            "Type", ["Expense", "Income"]
        )

        entry_date = st.date_input("Date", value=date.today())

        if entry_type == "Expense":
            categories = EXPENSE_CATEGORIES
        else:
            categories = INCOME_CATEGORIES

        category = st.selectbox("Category", categories)

        amount = st.number_input(
            "Amount (₹)",
            min_value=0.0,
            step=50.0,
            format="%.2f"
        )

        note = st.text_input("Description (optional)")

        submitted = st.form_submit_button("Save Transaction")

        if submitted:
            if amount <= 0:
                st.error("Amount must be greater than zero.")
            else:
                add_transaction(
                    entry_date,
                    entry_type,
                    category,
                    amount,
                    note
                )
                st.success("Transaction saved successfully!")


# 7. View and delete records
elif page == "Records":
    st.title("📋 Transaction Records")

    df = get_transactions()

    if df.empty:
        st.info("No records available yet.")
    else:
        selected_type = st.selectbox(
            "Filter records",
            ["All", "Income", "Expense"]
        )

        filtered = df.copy()

        if selected_type != "All":
            filtered = filtered[
                filtered["entry_type"] == selected_type
            ]

        st.dataframe(
            filtered,
            use_container_width=True,
            hide_index=True
        )

        if not filtered.empty:
            selected_id = st.selectbox(
                "Select transaction ID to delete",
                filtered["id"].tolist()
            )

            if st.button("Delete Selected Transaction"):
                remove_transaction(selected_id)
                st.success("Transaction deleted.")
                st.rerun()


# 8. Import and export CSV
elif page == "Import / Export":
    st.title("📂 Import and Export")

    df = get_transactions()

    if df.empty:
        st.info("Add transactions before exporting.")
    else:
        csv_data = df.drop(columns=["id"]).to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download Transactions as CSV",
            data=csv_data,
            file_name="smartspend_transactions.csv",
            mime="text/csv"
        )

    st.divider()
    st.subheader("Import Transactions")

    st.write(
        "Your CSV must contain entry_date, entry_type, "
        "category, and amount. The note column is optional."
    )

    uploaded = st.file_uploader(
        "Choose a CSV file",
        type=["csv"]
    )

    if uploaded is not None:
        try:
            incoming = pd.read_csv(uploaded)

            required = {
                "entry_date", "entry_type", "category", "amount"
            }

            if not required.issubset(incoming.columns):
                st.error("Your CSV is missing required columns.")

            elif incoming.empty:
                st.warning("The CSV has no transactions.")

            else:
                incoming["entry_date"] = pd.to_datetime(
                    incoming["entry_date"], errors="raise"
                ).dt.date

                incoming["amount"] = pd.to_numeric(
                    incoming["amount"], errors="raise"
                )

                incoming["entry_type"] = (
                    incoming["entry_type"]
                    .astype(str).str.strip().str.title()
                )

                incoming["category"] = (
                    incoming["category"].astype(str).str.strip()
                )

                if "note" not in incoming.columns:
                    incoming["note"] = ""

                valid = (
                    incoming["entry_type"].isin(["Income", "Expense"])
                    & incoming["amount"].gt(0)
                    & incoming["category"].notna()
                    & incoming["category"].ne("")
                )

                if not valid.all():
                    st.error(
                        "Check your CSV: use Income or Expense, "
                        "positive amounts, and non-empty categories."
                    )
                else:
                    st.dataframe(
                        incoming,
                        use_container_width=True
                    )

                    if st.button("Import These Transactions"):
                        to_save = incoming[
                            ["entry_date", "entry_type", "category",
                             "amount", "note"]
                        ].copy()

                        to_save["entry_date"] = (
                            to_save["entry_date"].astype(str)
                        )
                        to_save["session_id"] = SESSION_ID

                        to_save = to_save[
                            ["session_id", "entry_date", "entry_type",
                             "category", "amount", "note"]
                        ]

                        with connect_db() as conn:
                            to_save.to_sql(
                                "transactions",
                                conn,
                                if_exists="append",
                                index=False
                            )

                        st.success(
                            f"Imported {len(to_save)} transactions."
                        )
                        st.rerun()

        except (ValueError, TypeError, KeyError) as error:
            st.error(f"Could not import the CSV: {error}")
