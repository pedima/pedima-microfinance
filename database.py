import sqlite3
from datetime import datetime, timedelta
import pandas as pd
import os

DB_NAME = "microfinance.db"

def init_db():
    """Initialize the database with loans table"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            id_number TEXT,
            email TEXT,
            phone TEXT,
            principal_amount REAL NOT NULL,
            interest_rate REAL NOT NULL DEFAULT 0.0,
            total_amount REAL NOT NULL,
            due_date TEXT NOT NULL,
            created_date TEXT NOT NULL,
            status TEXT DEFAULT 'unpaid',
            notes TEXT,
            kyc_document TEXT,
            contract_document TEXT
        )
    """)
    
    # Check if we need to add new columns to existing table
    c.execute("PRAGMA table_info(loans)")
    columns = [column[1] for column in c.fetchall()]
    
    if 'id_number' not in columns:
        c.execute("ALTER TABLE loans ADD COLUMN id_number TEXT")
    
    if 'kyc_document' not in columns:
        c.execute("ALTER TABLE loans ADD COLUMN kyc_document TEXT")
        
    if 'contract_document' not in columns:
        c.execute("ALTER TABLE loans ADD COLUMN contract_document TEXT")
    
    if 'principal_amount' not in columns:
        c.execute("ALTER TABLE loans ADD COLUMN principal_amount REAL DEFAULT 0")
        c.execute("ALTER TABLE loans ADD COLUMN interest_rate REAL DEFAULT 0.0")
        c.execute("ALTER TABLE loans ADD COLUMN total_amount REAL DEFAULT 0")
        # Migrate existing data
        c.execute("UPDATE loans SET principal_amount = amount, total_amount = amount WHERE principal_amount = 0")
    
    conn.commit()
    conn.close()
    
    # Create uploads directory if it doesn't exist
    if not os.path.exists("uploads"):
        os.makedirs("uploads")
    if not os.path.exists("uploads/kyc"):
        os.makedirs("uploads/kyc")
    if not os.path.exists("uploads/contracts"):
        os.makedirs("uploads/contracts")

def calculate_total_amount(principal, monthly_interest_rate, days):
    """Calculate total amount with monthly interest rate"""
    if monthly_interest_rate <= 0:
        return principal
    
    # Monthly interest calculation: Principal + (Principal * Monthly_Rate * (Days/30))
    # Convert days to months (30 days per month)
    months = days / 30.0
    interest = principal * (monthly_interest_rate / 100) * months
    return principal + interest

def save_uploaded_file(uploaded_file, file_type, loan_id):
    """Save uploaded file and return the file path"""
    if uploaded_file is not None:
        # Create filename with loan ID and timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = uploaded_file.name.split('.')[-1]
        filename = f"loan_{loan_id}_{timestamp}.{file_extension}"
        
        # Determine directory based on file type
        if file_type == "kyc":
            file_path = os.path.join("uploads", "kyc", filename)
        else:  # contract
            file_path = os.path.join("uploads", "contracts", filename)
        
        # Save the file
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        return file_path
    return None

def add_loan(customer_name, id_number, email, phone, principal_amount, monthly_interest_rate, days_until_due, notes="", kyc_file=None, contract_file=None):
    """Add a new loan to the database"""
    due_date = (datetime.now() + timedelta(days=days_until_due)).strftime("%Y-%m-%d")
    created_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Calculate total amount with monthly interest
    total_amount = calculate_total_amount(principal_amount, monthly_interest_rate, days_until_due)
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT INTO loans (customer_name, id_number, email, phone, principal_amount, interest_rate, total_amount, due_date, created_date, notes, kyc_document, contract_document) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (customer_name, id_number, email, phone, principal_amount, monthly_interest_rate, total_amount, due_date, created_date, notes, None, None))
    conn.commit()
    loan_id = c.lastrowid
    
    # Save uploaded files if provided
    kyc_path = save_uploaded_file(kyc_file, "kyc", loan_id) if kyc_file else None
    contract_path = save_uploaded_file(contract_file, "contract", loan_id) if contract_file else None
    
    # Update loan record with file paths
    if kyc_path or contract_path:
        c.execute("""
            UPDATE loans SET kyc_document = ?, contract_document = ? WHERE id = ?
        """, (kyc_path, contract_path, loan_id))
        conn.commit()
    
    conn.close()
    return loan_id, due_date, total_amount

def get_all_loans():
    """Get all loans from database"""
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM loans ORDER BY due_date ASC", conn)
    conn.close()
    return df

def get_unpaid_loans():
    """Get all unpaid loans"""
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM loans WHERE status='unpaid' ORDER BY due_date ASC", conn)
    conn.close()
    return df

def get_due_today_loans():
    """Get loans due today"""
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM loans WHERE status='unpaid' AND due_date=? ORDER BY customer_name", conn, params=(today,))
    conn.close()
    return df

def get_overdue_loans():
    """Get overdue loans"""
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM loans WHERE status='unpaid' AND due_date<? ORDER BY due_date ASC", conn, params=(today,))
    conn.close()
    return df

def mark_loan_as_paid(loan_id):
    """Mark a loan as paid"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE loans SET status='paid' WHERE id=?", (loan_id,))
    conn.commit()
    conn.close()

def delete_loan(loan_id):
    """Delete a loan from database"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Get file paths before deleting
    loan_data = pd.read_sql_query("SELECT kyc_document, contract_document FROM loans WHERE id=?", conn, params=(loan_id,))
    
    if not loan_data.empty:
        kyc_path = loan_data.iloc[0]['kyc_document']
        contract_path = loan_data.iloc[0]['contract_document']
        
        # Delete physical files
        if kyc_path and os.path.exists(kyc_path):
            os.remove(kyc_path)
        if contract_path and os.path.exists(contract_path):
            os.remove(contract_path)
    
    c.execute("DELETE FROM loans WHERE id=?", (loan_id,))
    conn.commit()
    conn.close()

def get_loan_stats():
    """Get loan statistics"""
    conn = sqlite3.connect(DB_NAME)
    
    # Total loans
    total_loans = pd.read_sql_query("SELECT COUNT(*) as count FROM loans", conn).iloc[0]['count']
    
    # Unpaid loans
    unpaid_loans = pd.read_sql_query("SELECT COUNT(*) as count FROM loans WHERE status='unpaid'", conn).iloc[0]['count']
    
    # Total amount outstanding (use total_amount, fallback to principal_amount)
    outstanding_query = """
        SELECT SUM(COALESCE(total_amount, principal_amount)) as total 
        FROM loans WHERE status='unpaid'
    """
    outstanding_amount = pd.read_sql_query(outstanding_query, conn).iloc[0]['total'] or 0
    
    # Total amount paid (use total_amount, fallback to principal_amount)
    paid_query = """
        SELECT SUM(COALESCE(total_amount, principal_amount)) as total 
        FROM loans WHERE status='paid'
    """
    paid_amount = pd.read_sql_query(paid_query, conn).iloc[0]['total'] or 0
    
    # Overdue loans
    today = datetime.now().strftime("%Y-%m-%d")
    overdue_loans = pd.read_sql_query("SELECT COUNT(*) as count FROM loans WHERE status='unpaid' AND due_date<?", conn, params=(today,)).iloc[0]['count']
    
    # Interest statistics
    total_principal = pd.read_sql_query("SELECT SUM(COALESCE(principal_amount, 0)) as total FROM loans WHERE status='unpaid'", conn).iloc[0]['total'] or 0
    total_interest = outstanding_amount - total_principal
    
    # Document statistics
    kyc_uploaded = pd.read_sql_query("SELECT COUNT(*) as count FROM loans WHERE kyc_document IS NOT NULL", conn).iloc[0]['count']
    contracts_uploaded = pd.read_sql_query("SELECT COUNT(*) as count FROM loans WHERE contract_document IS NOT NULL", conn).iloc[0]['count']
    
    conn.close()
    
    return {
        'total_loans': total_loans,
        'unpaid_loans': unpaid_loans,
        'outstanding_amount': outstanding_amount,
        'paid_amount': paid_amount,
        'overdue_loans': overdue_loans,
        'total_principal': total_principal,
        'total_interest': total_interest,
        'kyc_uploaded': kyc_uploaded,
        'contracts_uploaded': contracts_uploaded
    }