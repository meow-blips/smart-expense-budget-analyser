"""
Smart Expense & Budget Analyser — Flask Application
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from mysql.connector import Error
from functools import wraps
from datetime import date
import os

app = Flask(__name__)
app.secret_key = "expense_analyser_secret_key_2026"

# ── MySQL connection helper ───────────────────────────────────
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "200631@"),
    "database": os.environ.get("DB_NAME", "expense_analyser"),
    "port": int(os.environ.get("DB_PORT", 3306))
}


def get_db():
    """Return a new MySQL connection."""
    return mysql.connector.connect(**DB_CONFIG)


# ── Auth decorator ────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


# ══════════════════════════════════════════════════════════════
#  AUTH ROUTES
# ══════════════════════════════════════════════════════════════

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                (username, email, password),
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except Error as e:
            flash(f"Error: {e}", "danger")
        finally:
            cur.close()
            conn.close()
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        try:
            conn = get_db()
            cur = conn.cursor(dictionary=True)
            cur.execute(
                "SELECT * FROM users WHERE username=%s AND password=%s",
                (username, password),
            )
            user = cur.fetchone()
            if user:
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                flash("Logged in successfully.", "success")
                return redirect(url_for("dashboard"))
            else:
                flash("Invalid credentials.", "danger")
        except Error as e:
            flash(f"Error: {e}", "danger")
        finally:
            cur.close()
            conn.close()
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("login"))


# ══════════════════════════════════════════════════════════════
#  DASHBOARD
# ══════════════════════════════════════════════════════════════

@app.route("/")
@login_required
def dashboard():
    uid = session["user_id"]
    today = date.today()
    m, y = today.month, today.year
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # Total expenses this month
    cur.execute(
        "SELECT COALESCE(SUM(amount),0) AS total FROM expenses "
        "WHERE user_id=%s AND MONTH(expense_date)=%s AND YEAR(expense_date)=%s",
        (uid, m, y),
    )
    total_expenses = cur.fetchone()["total"]

    # Total income this month
    cur.execute(
        "SELECT COALESCE(SUM(amount),0) AS total FROM income "
        "WHERE user_id=%s AND MONTH(income_date)=%s AND YEAR(income_date)=%s",
        (uid, m, y),
    )
    total_income = cur.fetchone()["total"]

    # Recent 5 expenses
    cur.execute(
        "SELECT e.*, c.category_name FROM expenses e "
        "JOIN categories c ON e.category_id=c.category_id "
        "WHERE e.user_id=%s ORDER BY e.expense_date DESC LIMIT 5",
        (uid,),
    )
    recent_expenses = cur.fetchall()

    # Budget utilisation (stored procedure)
    cur.callproc("GetMonthlyReport", (uid, m, y))
    budget_report = []
    for result in cur.stored_results():
        budget_report = result.fetchall()

    cur.close()
    conn.close()
    return render_template(
        "dashboard.html",
        total_expenses=total_expenses,
        total_income=total_income,
        balance=total_income - total_expenses,
        recent=recent_expenses,
        budget_report=budget_report,
        month=today.strftime("%B %Y"),
    )


# ══════════════════════════════════════════════════════════════
#  EXPENSES
# ══════════════════════════════════════════════════════════════

@app.route("/expenses")
@login_required
def expenses():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(
        "SELECT e.*, c.category_name FROM expenses e "
        "JOIN categories c ON e.category_id=c.category_id "
        "WHERE e.user_id=%s ORDER BY e.expense_date DESC",
        (uid,),
    )
    rows = cur.fetchall()
    cur.execute("SELECT * FROM categories WHERE category_type='expense'")
    cats = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("expenses.html", expenses=rows, categories=cats)


@app.route("/expenses/add", methods=["POST"])
@login_required
def add_expense():
    uid = session["user_id"]
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO expenses (user_id, category_id, amount, description, expense_date) "
            "VALUES (%s,%s,%s,%s,%s)",
            (
                uid,
                request.form["category_id"],
                request.form["amount"],
                request.form["description"],
                request.form["expense_date"],
            ),
        )
        conn.commit()
        flash("Expense added.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("expenses"))


@app.route("/expenses/delete/<int:eid>")
@login_required
def delete_expense(eid):
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM expenses WHERE expense_id=%s AND user_id=%s", (eid, session["user_id"]))
        conn.commit()
        flash("Expense deleted.", "info")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("expenses"))


# ══════════════════════════════════════════════════════════════
#  INCOME
# ══════════════════════════════════════════════════════════════

@app.route("/income")
@login_required
def income_page():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(
        "SELECT * FROM income WHERE user_id=%s ORDER BY income_date DESC", (uid,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("income.html", incomes=rows)


@app.route("/income/add", methods=["POST"])
@login_required
def add_income():
    uid = session["user_id"]
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO income (user_id, amount, source, income_date) VALUES (%s,%s,%s,%s)",
            (uid, request.form["amount"], request.form["source"], request.form["income_date"]),
        )
        conn.commit()
        flash("Income added.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("income_page"))


@app.route("/income/delete/<int:iid>")
@login_required
def delete_income(iid):
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM income WHERE income_id=%s AND user_id=%s", (iid, session["user_id"]))
        conn.commit()
        flash("Income deleted.", "info")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("income_page"))


# ══════════════════════════════════════════════════════════════
#  BUDGETS
# ══════════════════════════════════════════════════════════════

@app.route("/budgets")
@login_required
def budgets():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(
        "SELECT b.*, c.category_name FROM budgets b "
        "JOIN categories c ON b.category_id=c.category_id "
        "WHERE b.user_id=%s ORDER BY b.budget_year DESC, b.budget_month DESC",
        (uid,),
    )
    rows = cur.fetchall()
    cur.execute("SELECT * FROM categories WHERE category_type='expense'")
    cats = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("budgets.html", budgets=rows, categories=cats)


@app.route("/budgets/add", methods=["POST"])
@login_required
def add_budget():
    uid = session["user_id"]
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO budgets (user_id, category_id, monthly_limit, budget_month, budget_year) "
            "VALUES (%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE monthly_limit=%s",
            (
                uid,
                request.form["category_id"],
                request.form["monthly_limit"],
                request.form["budget_month"],
                request.form["budget_year"],
                request.form["monthly_limit"],
            ),
        )
        conn.commit()
        flash("Budget saved.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("budgets"))


@app.route("/budgets/delete/<int:bid>")
@login_required
def delete_budget(bid):
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM budgets WHERE budget_id=%s AND user_id=%s", (bid, session["user_id"]))
        conn.commit()
        flash("Budget deleted.", "info")
    except Error as e:
        flash(f"Error: {e}", "danger")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("budgets"))


# ══════════════════════════════════════════════════════════════
#  REPORTS  (calls the stored procedure)
# ══════════════════════════════════════════════════════════════

@app.route("/reports", methods=["GET", "POST"])
@login_required
def reports():
    uid = session["user_id"]
    report = []
    sel_month = date.today().month
    sel_year = date.today().year

    if request.method == "POST":
        sel_month = int(request.form["month"])
        sel_year = int(request.form["year"])

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.callproc("GetMonthlyReport", (uid, sel_month, sel_year))
    for result in cur.stored_results():
        report = result.fetchall()

    # Audit log
    cur.execute(
        "SELECT al.*, c.category_name FROM expense_audit_log al "
        "JOIN categories c ON al.category_id=c.category_id "
        "WHERE al.user_id=%s ORDER BY al.logged_at DESC LIMIT 10",
        (uid,),
    )
    audit = cur.fetchall()

    cur.close()
    conn.close()
    return render_template(
        "reports.html",
        report=report,
        audit=audit,
        sel_month=sel_month,
        sel_year=sel_year,
    )


# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app.run(debug=True)
