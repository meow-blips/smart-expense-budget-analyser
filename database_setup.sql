-- ============================================================
-- Smart Expense & Budget Analyser — Database Setup
-- ============================================================

CREATE DATABASE IF NOT EXISTS expense_analyser;
USE expense_analyser;

-- ────────────────────────────────────────────────────────────
-- TABLE 1: users
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    user_id      INT AUTO_INCREMENT PRIMARY KEY,
    username     VARCHAR(50)  NOT NULL UNIQUE,
    email        VARCHAR(100) NOT NULL UNIQUE,
    password     VARCHAR(255) NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ────────────────────────────────────────────────────────────
-- TABLE 2: categories
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(50) NOT NULL UNIQUE,
    category_type ENUM('expense', 'income') NOT NULL DEFAULT 'expense'
);

-- ────────────────────────────────────────────────────────────
-- TABLE 3: expenses
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS expenses (
    expense_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT NOT NULL,
    category_id  INT NOT NULL,
    amount       DECIMAL(10,2) NOT NULL,
    description  VARCHAR(255),
    expense_date DATE NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE CASCADE
);

-- ────────────────────────────────────────────────────────────
-- TABLE 4: income
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS income (
    income_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    amount      DECIMAL(10,2) NOT NULL,
    source      VARCHAR(100) NOT NULL,
    income_date DATE NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- ────────────────────────────────────────────────────────────
-- TABLE 5: budgets
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS budgets (
    budget_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    category_id   INT NOT NULL,
    monthly_limit DECIMAL(10,2) NOT NULL,
    budget_month  INT NOT NULL,
    budget_year   INT NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE CASCADE,
    UNIQUE KEY unique_budget (user_id, category_id, budget_month, budget_year)
);

-- ────────────────────────────────────────────────────────────
-- TABLE 6: expense_audit_log  (used by the trigger)
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS expense_audit_log (
    log_id     INT AUTO_INCREMENT PRIMARY KEY,
    expense_id INT NOT NULL,
    user_id    INT NOT NULL,
    category_id INT NOT NULL,
    amount     DECIMAL(10,2) NOT NULL,
    action     VARCHAR(20) NOT NULL,
    logged_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ────────────────────────────────────────────────────────────
-- TRIGGER: after_expense_insert
-- Logs every new expense into the audit table.
-- ────────────────────────────────────────────────────────────
DROP TRIGGER IF EXISTS after_expense_insert;

DELIMITER //
CREATE TRIGGER after_expense_insert
AFTER INSERT ON expenses
FOR EACH ROW
BEGIN
    INSERT INTO expense_audit_log (expense_id, user_id, category_id, amount, action)
    VALUES (NEW.expense_id, NEW.user_id, NEW.category_id, NEW.amount, 'INSERT');
END //
DELIMITER ;

-- ────────────────────────────────────────────────────────────
-- STORED PROCEDURE: GetMonthlyReport
-- Returns a per-category expense summary alongside the budget
-- limit for a given user / month / year.
-- ────────────────────────────────────────────────────────────
DROP PROCEDURE IF EXISTS GetMonthlyReport;

DELIMITER //
CREATE PROCEDURE GetMonthlyReport(
    IN p_user_id INT,
    IN p_month   INT,
    IN p_year    INT
)
BEGIN
    SELECT
        c.category_name,
        COALESCE(SUM(e.amount), 0)        AS total_spent,
        COALESCE(b.monthly_limit, 0)      AS budget_limit,
        COALESCE(b.monthly_limit, 0)
            - COALESCE(SUM(e.amount), 0)  AS remaining
    FROM categories c
    LEFT JOIN expenses e
        ON  e.category_id = c.category_id
        AND e.user_id     = p_user_id
        AND MONTH(e.expense_date) = p_month
        AND YEAR(e.expense_date)  = p_year
    LEFT JOIN budgets b
        ON  b.category_id  = c.category_id
        AND b.user_id      = p_user_id
        AND b.budget_month  = p_month
        AND b.budget_year   = p_year
    WHERE c.category_type = 'expense'
    GROUP BY c.category_id, c.category_name, b.monthly_limit
    ORDER BY total_spent DESC;
END //
DELIMITER ;

-- ────────────────────────────────────────────────────────────
-- Seed default expense categories
-- ────────────────────────────────────────────────────────────
INSERT IGNORE INTO categories (category_name, category_type) VALUES
    ('Food & Dining',    'expense'),
    ('Transport',        'expense'),
    ('Utilities',        'expense'),
    ('Entertainment',    'expense'),
    ('Healthcare',       'expense'),
    ('Education',        'expense'),
    ('Shopping',         'expense'),
    ('Rent',             'expense'),
    ('Salary',           'income'),
    ('Freelance',        'income'),
    ('Investment',       'income');
