import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import database as db
import email_service
import sms_service
import plotly.express as px
import plotly.graph_objects as go
import os

# Page configuration
st.set_page_config(
    page_title="Pedima Microfinance Management",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize database
db.init_db()

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .overdue {
        background-color: #ffebee;
        border-left-color: #f44336;
    }
    .due-today {
        background-color: #fff3e0;
        border-left-color: #ff9800;
    }
    .paid {
        background-color: #e8f5e8;
        border-left-color: #4caf50;
    }
    .interest-info {
        background-color: #e3f2fd;
        padding: 0.5rem;
        border-radius: 0.25rem;
        margin: 0.5rem 0;
    }
    .document-upload {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border: 2px dashed #dee2e6;
        margin: 0.5rem 0;
    }
    .submit-button {
        background-color: #28a745;
        color: white;
        font-weight: bold;
        padding: 0.75rem 2rem;
        border-radius: 0.5rem;
        border: none;
        font-size: 1.1rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

def format_currency(amount):
    """Format amount in Tanzanian Shillings"""
    return f"TZS {amount:,.0f}"

def calculate_interest_preview(principal, monthly_rate, days):
    """Calculate and return interest details for preview"""
    if monthly_rate <= 0:
        return {
            'principal': principal,
            'interest': 0,
            'total': principal,
            'rate_display': "0%"
        }
    
    months = days / 30.0
    interest = principal * (monthly_rate / 100) * months
    return {
        'principal': principal,
        'interest': interest,
        'total': principal + interest,
        'rate_display': f"{monthly_rate}%",
        'months': months
    }

def main():
    st.title("💰 Pedima Microfinance Management System")
    st.markdown("---")
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.selectbox(
        "Choose a page",
        ["Dashboard", "Add New Loan", "Manage Loans", "Send Reminders", "Documents", "Settings"]
    )
    
    if page == "Dashboard":
        show_dashboard()
    elif page == "Add New Loan":
        show_add_loan()
    elif page == "Manage Loans":
        show_manage_loans()
    elif page == "Send Reminders":
        show_send_reminders()
    elif page == "Documents":
        show_documents()
    elif page == "Settings":
        show_settings()

def show_dashboard():
    st.header("📊 Dashboard")
    
    # Get statistics
    stats = db.get_loan_stats()
    
    # Display metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Loans", stats['total_loans'])
        st.metric("Unpaid Loans", stats['unpaid_loans'])
    
    with col2:
        st.metric("Outstanding Amount", format_currency(stats['outstanding_amount']))
        st.metric("Paid Amount", format_currency(stats['paid_amount']))
    
    with col3:
        st.metric("Total Interest", format_currency(stats['total_interest']))
        st.metric("Overdue Loans", stats['overdue_loans'], delta_color="inverse")
    
    with col4:
        st.metric("KYC Documents", stats['kyc_uploaded'])
        st.metric("Contracts", stats['contracts_uploaded'])
    
    st.markdown("---")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        # Loan status pie chart
        if stats['total_loans'] > 0:
            fig_pie = go.Figure(data=[go.Pie(
                labels=['Paid', 'Unpaid'],
                values=[stats['total_loans'] - stats['unpaid_loans'], stats['unpaid_loans']],
                hole=0.4
            )])
            fig_pie.update_layout(title="Loan Status Distribution")
            st.plotly_chart(fig_pie, use_container_width=True)
    
    with col2:
        # Amount distribution with principal vs interest
        if stats['total_loans'] > 0:
            fig_bar = go.Figure(data=[
                go.Bar(name='Principal Outstanding', x=['Outstanding'], y=[stats['total_principal']]),
                go.Bar(name='Interest Outstanding', x=['Outstanding'], y=[stats['total_interest']]),
                go.Bar(name='Paid Amount', x=['Paid'], y=[stats['paid_amount']])
            ])
            fig_bar.update_layout(
                title="Amount Distribution (TZS)", 
                barmode='stack',
                yaxis_title="Amount (TZS)"
            )
            st.plotly_chart(fig_bar, use_container_width=True)
    
    # Recent activity
    st.subheader("📋 Recent Loans")
    all_loans = db.get_all_loans()
    if not all_loans.empty:
        recent_loans = all_loans.head(10).copy()
        
        # Format display columns
        display_columns = ['customer_name', 'id_number', 'principal_amount', 'interest_rate', 'total_amount', 'due_date', 'status']
        if all(col in recent_loans.columns for col in display_columns):
            recent_display = recent_loans[display_columns].copy()
            recent_display['principal_amount'] = recent_display['principal_amount'].apply(format_currency)
            recent_display['total_amount'] = recent_display['total_amount'].apply(format_currency)
            recent_display['interest_rate'] = recent_display['interest_rate'].apply(lambda x: f"{x}%")
            
            # Rename columns for better display
            recent_display.columns = ['Customer', 'ID Number', 'Principal', 'Monthly Rate', 'Total Amount', 'Due Date', 'Status']
            st.dataframe(recent_display, use_container_width=True)
        else:
            st.dataframe(recent_loans, use_container_width=True)
    else:
        st.info("No loans found. Add your first loan using the 'Add New Loan' page.")
    
    # Alerts
    st.subheader("🚨 Alerts")
    
    # Overdue loans
    overdue_loans = db.get_overdue_loans()
    if not overdue_loans.empty:
        st.error(f"⚠️ {len(overdue_loans)} loans are overdue!")
        with st.expander("View Overdue Loans"):
            display_loans = overdue_loans[['customer_name', 'id_number', 'total_amount', 'due_date', 'phone', 'email']].copy()
            display_loans['total_amount'] = display_loans['total_amount'].apply(format_currency)
            st.dataframe(display_loans, use_container_width=True)
    
    # Due today
    due_today = db.get_due_today_loans()
    if not due_today.empty:
        st.warning(f"📅 {len(due_today)} loans are due today!")
        with st.expander("View Loans Due Today"):
            display_loans = due_today[['customer_name', 'id_number', 'total_amount', 'due_date', 'phone', 'email']].copy()
            display_loans['total_amount'] = display_loans['total_amount'].apply(format_currency)
            st.dataframe(display_loans, use_container_width=True)

def show_add_loan():
    st.header("➕ Add New Loan")
    st.markdown("Fill in all required fields marked with * to create a new loan.")
    
    with st.form("add_loan_form", clear_on_submit=True):
        st.markdown("### 👤 Customer Information")
        col1, col2 = st.columns(2)
        
        with col1:
            customer_name = st.text_input("Customer Name*", placeholder="Enter customer name", help="Full name of the customer")
            id_number = st.text_input("ID Number*", placeholder="Enter national ID or passport number", help="National ID or passport number")
            email = st.text_input("Email", placeholder="customer@example.com", help="Customer's email address (optional)")
        
        with col2:
            phone = st.text_input("Phone Number", placeholder="+255712345678", help="Customer's phone number (optional)")
            notes = st.text_area("Notes", placeholder="Additional notes about the loan", help="Any additional information about the loan")
        
        st.markdown("### 💰 Loan Details")
        col1, col2 = st.columns(2)
        
        with col1:
            principal_amount = st.number_input("Principal Amount (TZS)*", min_value=1000.0, step=1000.0, format="%.0f", help="The amount to be loaned")
            monthly_interest_rate = st.number_input("Monthly Interest Rate (%)*", min_value=0.0, max_value=50.0, step=0.5, format="%.1f", help="Monthly interest rate percentage", value=5.0)
        
        with col2:
            days_until_due = st.number_input("Days Until Due*", min_value=1, value=30, step=1, help="Number of days until the loan is due")
        
        # Document upload section
        st.markdown("### 📄 Document Upload")
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown('<div class="document-upload">', unsafe_allow_html=True)
            st.write("**KYC Document** (ID, Passport, etc.)")
            kyc_file = st.file_uploader(
                "Upload KYC Document", 
                type=['pdf', 'jpg', 'jpeg', 'png', 'doc', 'docx'],
                key="kyc_upload",
                help="Upload customer identification documents"
            )
            st.markdown('</div>', unsafe_allow_html=True)
        
        with col2:
            st.markdown('<div class="document-upload">', unsafe_allow_html=True)
            st.write("**Loan Contract**")
            contract_file = st.file_uploader(
                "Upload Loan Contract", 
                type=['pdf', 'doc', 'docx'],
                key="contract_upload",
                help="Upload signed loan agreement"
            )
            st.markdown('</div>', unsafe_allow_html=True)
        
        # Live calculation preview
        if principal_amount > 0:
            preview = calculate_interest_preview(principal_amount, monthly_interest_rate, days_until_due)
            
            st.markdown("### 📊 Loan Calculation Preview")
            col1, col2, col3, col4, col5 = st.columns(5)
            
            with col1:
                st.metric("Principal Amount", format_currency(preview['principal']))
            
            with col2:
                st.metric("Monthly Rate", preview['rate_display'])
            
            with col3:
                st.metric("Loan Period", f"{preview['months']:.1f} months")
            
            with col4:
                st.metric("Interest Amount", format_currency(preview['interest']))
            
            with col5:
                st.metric("Total Amount", format_currency(preview['total']))
            
            if monthly_interest_rate > 0:
                st.info(f"💡 Monthly Interest calculation: {format_currency(principal_amount)} × {monthly_interest_rate}% × {preview['months']:.1f} months = {format_currency(preview['interest'])}")
        
        # Submit button with enhanced styling
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            submitted = st.form_submit_button(
                "💾 Create Loan", 
                type="primary", 
                use_container_width=True,
                help="Click to create the loan with the information provided above"
            )
        
        if submitted:
            # Validation
            if not customer_name:
                st.error("❌ Customer name is required!")
                return
            if not id_number:
                st.error("❌ ID number is required!")
                return
            if principal_amount <= 0:
                st.error("❌ Principal amount must be greater than 0!")
                return
            if monthly_interest_rate < 0:
                st.error("❌ Interest rate cannot be negative!")
                return
            if days_until_due <= 0:
                st.error("❌ Days until due must be greater than 0!")
                return
            
            try:
                # Show loading spinner
                with st.spinner("Creating loan..."):
                    loan_id, due_date, total_amount = db.add_loan(
                        customer_name, id_number, email, phone, 
                        principal_amount, monthly_interest_rate, days_until_due, 
                        notes, kyc_file, contract_file
                    )
                
                # Success message
                st.success(f"✅ Loan created successfully!")
                st.balloons()  # Celebration animation
                
                # Show loan summary in an info box
                st.info(f"**Loan ID:** {loan_id} | **Due Date:** {due_date}")
                
                # Show detailed loan summary
                with st.expander("📋 View Loan Summary", expanded=True):
                    summary_data = {
                        "Customer Name": customer_name,
                        "ID Number": id_number,
                        "Principal Amount": format_currency(principal_amount),
                        "Monthly Interest Rate": f"{monthly_interest_rate}%",
                        "Interest Amount": format_currency(total_amount - principal_amount),
                        "Total Amount Due": format_currency(total_amount),
                        "Due Date": due_date,
                        "Days Until Due": days_until_due,
                        "Email": email or "Not provided",
                        "Phone": phone or "Not provided",
                        "KYC Document": "✅ Uploaded" if kyc_file else "❌ Not uploaded",
                        "Contract": "✅ Uploaded" if contract_file else "❌ Not uploaded"
                    }
                    
                    for key, value in summary_data.items():
                        st.write(f"**{key}:** {value}")
                
                # Action buttons
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("➕ Add Another Loan"):
                        st.experimental_rerun()
                with col2:
                    if st.button("📋 View All Loans"):
                        st.session_state.page = "Manage Loans"
                        st.experimental_rerun()
                with col3:
                    if st.button("📊 Go to Dashboard"):
                        st.session_state.page = "Dashboard"
                        st.experimental_rerun()
                        
            except Exception as e:
                st.error(f"❌ Error creating loan: {str(e)}")
                st.write("Please check all fields and try again.")

def show_manage_loans():
    st.header("📋 Manage Loans")
    
    # Filter options
    col1, col2, col3 = st.columns(3)
    
    with col1:
        status_filter = st.selectbox("Filter by Status", ["All", "Unpaid", "Paid", "Overdue", "Due Today"])
    
    with col2:
        search_term = st.text_input("Search Customer/ID", placeholder="Enter customer name or ID number")
    
    with col3:
        sort_by = st.selectbox("Sort by", ["Due Date", "Customer Name", "Total Amount", "Created Date"])
    
    # Get loans based on filter
    if status_filter == "Unpaid":
        loans_df = db.get_unpaid_loans()
    elif status_filter == "Overdue":
        loans_df = db.get_overdue_loans()
    elif status_filter == "Due Today":
        loans_df = db.get_due_today_loans()
    else:
        loans_df = db.get_all_loans()
        if status_filter == "Paid":
            loans_df = loans_df[loans_df['status'] == 'paid']
    
    # Apply search filter
    if search_term:
        loans_df = loans_df[
            loans_df['customer_name'].str.contains(search_term, case=False, na=False) |
            loans_df['id_number'].str.contains(search_term, case=False, na=False)
        ]
    
    # Sort loans
    sort_columns = {
        "Due Date": "due_date",
        "Customer Name": "customer_name", 
        "Total Amount": "total_amount",
        "Created Date": "created_date"
    }
    if not loans_df.empty:
        loans_df = loans_df.sort_values(sort_columns[sort_by])
    
    st.markdown(f"**Found {len(loans_df)} loans**")
    
    if not loans_df.empty:
        # Display loans with action buttons
        for idx, loan in loans_df.iterrows():
            with st.container():
                col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
                
                with col1:
                    status_color = "🔴" if loan['status'] == 'unpaid' else "🟢"
                    st.write(f"{status_color} **{loan['customer_name']}**")
                    st.write(f"ID: {loan.get('id_number', 'N/A')}")
                    
                    # Display loan amounts
                    principal = loan.get('principal_amount', loan.get('total_amount', 0))
                    total = loan.get('total_amount', principal)
                    interest_rate = loan.get('interest_rate', 0)
                    
                    st.write(f"Principal: {format_currency(principal)}")
                    if interest_rate > 0:
                        interest_amount = total - principal
                        st.write(f"Monthly Interest ({interest_rate}%): {format_currency(interest_amount)}")
                    st.write(f"**Total: {format_currency(total)}**")
                    
                    # Document status
                    kyc_status = "✅" if loan.get('kyc_document') else "❌"
                    contract_status = "✅" if loan.get('contract_document') else "❌"
                    st.write(f"KYC: {kyc_status} | Contract: {contract_status}")
                    
                    if loan.get('notes'):
                        st.write(f"Notes: {loan['notes']}")
                
                with col2:
                    st.write(f"Due: {loan['due_date']}")
                    st.write(f"Status: {loan['status'].title()}")
                    
                    # Calculate days until due
                    due_date = datetime.strptime(loan['due_date'], "%Y-%m-%d")
                    today = datetime.now()
                    days_diff = (due_date - today).days
                    
                    if days_diff < 0:
                        st.write(f"🚨 {abs(days_diff)} days overdue")
                    elif days_diff == 0:
                        st.write("⚠️ Due today")
                    else:
                        st.write(f"📅 {days_diff} days remaining")
                
                with col3:
                    st.write(f"Email: {loan['email'] or 'N/A'}")
                    st.write(f"Phone: {loan['phone'] or 'N/A'}")
                    
                    # Document download buttons
                    if loan.get('kyc_document') and os.path.exists(loan['kyc_document']):
                        with open(loan['kyc_document'], "rb") as file:
                            st.download_button(
                                "📄 KYC",
                                file,
                                file_name=f"KYC_{loan['customer_name']}.{loan['kyc_document'].split('.')[-1]}",
                                key=f"kyc_{loan['id']}"
                            )
                    
                    if loan.get('contract_document') and os.path.exists(loan['contract_document']):
                        with open(loan['contract_document'], "rb") as file:
                            st.download_button(
                                "📋 Contract",
                                file,
                                file_name=f"Contract_{loan['customer_name']}.{loan['contract_document'].split('.')[-1]}",
                                key=f"contract_{loan['id']}"
                            )
                
                with col4:
                    if loan['status'] == 'unpaid':
                        if st.button(f"Mark as Paid", key=f"pay_{loan['id']}"):
                            db.mark_loan_as_paid(loan['id'])
                            st.success("Loan marked as paid!")
                            st.experimental_rerun()
                    
                    if st.button(f"Delete", key=f"del_{loan['id']}", type="secondary"):
                        if st.session_state.get(f"confirm_delete_{loan['id']}", False):
                            db.delete_loan(loan['id'])
                            st.success("Loan deleted!")
                            st.experimental_rerun()
                        else:
                            st.session_state[f"confirm_delete_{loan['id']}"] = True
                            st.warning("Click again to confirm deletion")
                
                st.markdown("---")
    else:
        st.info("No loans found matching your criteria.")

def show_documents():
    st.header("📄 Document Management")
    
    # Document statistics
    stats = db.get_loan_stats()
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Total Loans", stats['total_loans'])
    with col2:
        st.metric("KYC Documents", stats['kyc_uploaded'])
    with col3:
        st.metric("Contracts", stats['contracts_uploaded'])
    
    st.markdown("---")
    
    # Document overview
    all_loans = db.get_all_loans()
    if not all_loans.empty:
        st.subheader("📊 Document Status Overview")
        
        # Filter for document status
        doc_filter = st.selectbox("Filter by Document Status", 
                                 ["All", "Missing KYC", "Missing Contract", "Complete Documentation", "No Documents"])
        
        if doc_filter == "Missing KYC":
            filtered_loans = all_loans[all_loans['kyc_document'].isna()]
        elif doc_filter == "Missing Contract":
            filtered_loans = all_loans[all_loans['contract_document'].isna()]
        elif doc_filter == "Complete Documentation":
            filtered_loans = all_loans[all_loans['kyc_document'].notna() & all_loans['contract_document'].notna()]
        elif doc_filter == "No Documents":
            filtered_loans = all_loans[all_loans['kyc_document'].isna() & all_loans['contract_document'].isna()]
        else:
            filtered_loans = all_loans
        
        st.markdown(f"**Found {len(filtered_loans)} loans**")
        
        if not filtered_loans.empty:
            # Display document status
            for idx, loan in filtered_loans.iterrows():
                with st.container():
                    col1, col2, col3 = st.columns([2, 2, 1])
                    
                    with col1:
                        st.write(f"**{loan['customer_name']}** (ID: {loan.get('id_number', 'N/A')})")
                        st.write(f"Loan Amount: {format_currency(loan.get('total_amount', 0))}")
                        st.write(f"Status: {loan['status'].title()}")
                    
                    with col2:
                        kyc_status = "✅ Uploaded" if loan.get('kyc_document') else "❌ Missing"
                        contract_status = "✅ Uploaded" if loan.get('contract_document') else "❌ Missing"
                        st.write(f"KYC Document: {kyc_status}")
                        st.write(f"Contract: {contract_status}")
                    
                    with col3:
                        # Download buttons
                        if loan.get('kyc_document') and os.path.exists(loan['kyc_document']):
                            with open(loan['kyc_document'], "rb") as file:
                                st.download_button(
                                    "📄 KYC",
                                    file,
                                    file_name=f"KYC_{loan['customer_name']}.{loan['kyc_document'].split('.')[-1]}",
                                    key=f"doc_kyc_{loan['id']}"
                                )
                        
                        if loan.get('contract_document') and os.path.exists(loan['contract_document']):
                            with open(loan['contract_document'], "rb") as file:
                                st.download_button(
                                    "📋 Contract",
                                    file,
                                    file_name=f"Contract_{loan['customer_name']}.{loan['contract_document'].split('.')[-1]}",
                                    key=f"doc_contract_{loan['id']}"
                                )
                    
                    st.markdown("---")
        else:
            st.info("No loans found matching the selected criteria.")
    else:
        st.info("No loans found in the system.")

def show_send_reminders():
    st.header("📧📱 Send Email & SMS Reminders")
    
    # Check configurations
    smtp_config = st.session_state.get('smtp_config', {})
    sms_config = st.session_state.get('sms_config', {})
    
    # Configuration status
    col1, col2 = st.columns(2)
    with col1:
        if smtp_config.get('email'):
            st.success("✅ Email configuration ready")
        else:
            st.warning("⚠️ Email not configured")
    
    with col2:
        if sms_config.get('provider'):
            st.success("✅ SMS configuration ready")
        else:
            st.warning("⚠️ SMS not configured")
    
    st.markdown("---")
    
    # Get loans that need reminders
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📅 Loans Due Today")
        due_today = db.get_due_today_loans()
        
        if not due_today.empty:
            display_loans = due_today[['customer_name', 'id_number', 'email', 'phone', 'total_amount', 'due_date']].copy()
            display_loans['total_amount'] = display_loans['total_amount'].apply(format_currency)
            st.dataframe(display_loans, use_container_width=True)
            
            # Reminder buttons
            col1_1, col1_2 = st.columns(2)
            
            with col1_1:
                if smtp_config.get('email') and st.button("📧 Send Email Reminders", type="primary"):
                    results = email_service.send_bulk_reminders(due_today, smtp_config)
                    success_count = sum(1 for r in results if r['success'])
                    st.success(f"✅ Sent {success_count} out of {len(results)} email reminders!")
                    
                    with st.expander("View Email Results"):
                        for result in results:
                            if result['success']:
                                st.success(f"✅ {result['customer']} ({result['email']})")
                            else:
                                st.error(f"❌ {result['customer']} ({result['email']}): {result['message']}")
            
            with col1_2:
                if sms_config.get('provider') and st.button("📱 Send SMS Reminders", type="secondary"):
                    results = sms_service.send_bulk_sms_reminders(due_today, sms_config)
                    success_count = sum(1 for r in results if r['success'])
                    st.success(f"✅ Sent {success_count} out of {len(results)} SMS reminders!")
                    
                    with st.expander("View SMS Results"):
                        for result in results:
                            if result['success']:
                                st.success(f"✅ {result['customer']} ({result['phone']})")
                            else:
                                st.error(f"❌ {result['customer']} ({result['phone']}): {result['message']}")
        else:
            st.info("No loans due today.")
    
    with col2:
        st.subheader("🚨 Overdue Loans")
        overdue_loans = db.get_overdue_loans()
        
        if not overdue_loans.empty:
            display_loans = overdue_loans[['customer_name', 'id_number', 'email', 'phone', 'total_amount', 'due_date']].copy()
            display_loans['total_amount'] = display_loans['total_amount'].apply(format_currency)
            st.dataframe(display_loans, use_container_width=True)
            
            # Reminder buttons
            col2_1, col2_2 = st.columns(2)
            
            with col2_1:
                if smtp_config.get('email') and st.button("📧 Email Overdue", key="email_overdue"):
                    results = email_service.send_bulk_reminders(overdue_loans, smtp_config)
                    success_count = sum(1 for r in results if r['success'])
                    st.success(f"✅ Sent {success_count} out of {len(results)} email reminders!")
            
            with col2_2:
                if sms_config.get('provider') and st.button("📱 SMS Overdue", key="sms_overdue"):
                    results = sms_service.send_bulk_sms_reminders(overdue_loans, sms_config)
                    success_count = sum(1 for r in results if r['success'])
                    st.success(f"✅ Sent {success_count} out of {len(results)} SMS reminders!")
        else:
            st.info("No overdue loans.")
    
    st.markdown("---")
    
    # Send individual reminders
    st.subheader("📤 Send Individual Reminders")
    
    unpaid_loans = db.get_unpaid_loans()
    if not unpaid_loans.empty:
        # Filter customers with contact info
        email_customers = {f"{row['customer_name']} - {row.get('id_number', 'No ID')} ({format_currency(row.get('total_amount', 0))})": row['id'] 
                          for _, row in unpaid_loans.iterrows() if row['email']}
        
        phone_customers = {f"{row['customer_name']} - {row.get('id_number', 'No ID')} ({format_currency(row.get('total_amount', 0))})": row['id'] 
                          for _, row in unpaid_loans.iterrows() if row['phone']}
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**📧 Email Reminder**")
            if email_customers and smtp_config.get('email'):
                selected_email_customer = st.selectbox("Select Customer for Email", list(email_customers.keys()), key="email_select")
                
                if st.button("Send Email Reminder", key="send_email"):
                    loan_id = email_customers[selected_email_customer]
                    loan = unpaid_loans[unpaid_loans['id'] == loan_id].iloc[0]
                    
                    success, message = email_service.send_email_reminder(
                        loan['email'], loan['customer_name'], 
                        loan.get('total_amount', 0), loan['due_date'], smtp_config
                    )
                    
                    if success:
                        st.success(f"✅ Email sent to {loan['customer_name']}!")
                    else:
                        st.error(f"❌ Failed to send email: {message}")
            else:
                st.info("No customers with email addresses or email not configured.")
        
        with col2:
            st.write("**📱 SMS Reminder**")
            if phone_customers and sms_config.get('provider'):
                selected_phone_customer = st.selectbox("Select Customer for SMS", list(phone_customers.keys()), key="sms_select")
                
                if st.button("Send SMS Reminder", key="send_sms"):
                    loan_id = phone_customers[selected_phone_customer]
                    loan = unpaid_loans[unpaid_loans['id'] == loan_id].iloc[0]
                    
                    success, message = sms_service.send_sms_reminder(
                        loan['phone'], loan['customer_name'], 
                        loan.get('total_amount', 0), loan['due_date'], sms_config
                    )
                    
                    if success:
                        st.success(f"✅ SMS sent to {loan['customer_name']}!")
                    else:
                        st.error(f"❌ Failed to send SMS: {message}")
            else:
                st.info("No customers with phone numbers or SMS not configured.")
    else:
        st.info("No unpaid loans found.")

def show_settings():
    st.header("⚙️ Settings")
    
    # Email Configuration
    st.subheader("📧 Email Configuration")
    st.info("Configure your email settings to send automatic reminders to customers.")
    
    # Initialize session state for SMTP config
    if 'smtp_config' not in st.session_state:
        st.session_state.smtp_config = {}
    
    with st.form("smtp_config_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            email = st.text_input("Email Address", value=st.session_state.smtp_config.get('email', ''))
            password = st.text_input("Password", type="password", value=st.session_state.smtp_config.get('password', ''))
        
        with col2:
            smtp_server = st.text_input("SMTP Server", value=st.session_state.smtp_config.get('smtp_server', 'smtp.gmail.com'))
            smtp_port = st.number_input("SMTP Port", value=st.session_state.smtp_config.get('smtp_port', 587), min_value=1, max_value=65535)
        
        if st.form_submit_button("Save Email Configuration"):
            st.session_state.smtp_config = {
                'email': email,
                'password': password,
                'smtp_server': smtp_server,
                'smtp_port': smtp_port
            }
            st.success("✅ Email configuration saved!")
    
    # Test email configuration
    if st.session_state.smtp_config.get('email'):
        st.subheader("🧪 Test Email Configuration")
        test_email = st.text_input("Test Email Address")
        
        if st.button("Send Test Email"):
            if test_email:
                success, message = email_service.send_email_reminder(
                    test_email, "Test Customer", 1000000.00, 
                    datetime.now().strftime("%Y-%m-%d"), 
                    st.session_state.smtp_config
                )
                
                if success:
                    st.success("✅ Test email sent successfully!")
                else:
                    st.error(f"❌ Test email failed: {message}")
            else:
                st.warning("Please enter a test email address.")
    
    st.markdown("---")
    
    # SMS Configuration
    st.subheader("📱 SMS Configuration")
    st.info("Configure your SMS provider to send automatic SMS reminders to customers.")
    
    # Initialize session state for SMS config
    if 'sms_config' not in st.session_state:
        st.session_state.sms_config = {}
    
    # SMS Provider Selection
    provider = st.selectbox(
        "SMS Provider", 
        ["", "twilio", "africastalking", "nexmo"],
        index=["", "twilio", "africastalking", "nexmo"].index(st.session_state.sms_config.get('provider', '')) if st.session_state.sms_config.get('provider') in ["", "twilio", "africastalking", "nexmo"] else 0
    )
    
    if provider:
        # Show provider-specific instructions
        with st.expander(f"📋 {provider.title()} Setup Instructions"):
            st.markdown(sms_service.get_sms_provider_instructions(provider))
        
        with st.form("sms_config_form"):
            if provider == "twilio":
                col1, col2 = st.columns(2)
                with col1:
                    account_sid = st.text_input("Account SID", value=st.session_state.sms_config.get('account_sid', ''))
                    auth_token = st.text_input("Auth Token", type="password", value=st.session_state.sms_config.get('auth_token', ''))
                with col2:
                    from_number = st.text_input("From Number", value=st.session_state.sms_config.get('from_number', ''), placeholder="+1234567890")
                
                if st.form_submit_button("Save Twilio Configuration"):
                    st.session_state.sms_config = {
                        'provider': 'twilio',
                        'account_sid': account_sid,
                        'auth_token': auth_token,
                        'from_number': from_number
                    }
                    st.success("✅ Twilio SMS configuration saved!")
            
            elif provider == "africastalking":
                col1, col2 = st.columns(2)
                with col1:
                    username = st.text_input("Username", value=st.session_state.sms_config.get('username', ''))
                    api_key = st.text_input("API Key", type="password", value=st.session_state.sms_config.get('api_key', ''))
                with col2:
                    sender_id = st.text_input("Sender ID", value=st.session_state.sms_config.get('sender_id', 'PEDIMA'))
                
                if st.form_submit_button("Save Africa's Talking Configuration"):
                    st.session_state.sms_config = {
                        'provider': 'africastalking',
                        'username': username,
                        'api_key': api_key,
                        'sender_id': sender_id
                    }
                    st.success("✅ Africa's Talking SMS configuration saved!")
            
            elif provider == "nexmo":
                col1, col2 = st.columns(2)
                with col1:
                    api_key = st.text_input("API Key", value=st.session_state.sms_config.get('api_key', ''))
                    api_secret = st.text_input("API Secret", type="password", value=st.session_state.sms_config.get('api_secret', ''))
                with col2:
                    from_number = st.text_input("From Number/Name", value=st.session_state.sms_config.get('from_number', 'PEDIMA'))
                
                if st.form_submit_button("Save Vonage Configuration"):
                    st.session_state.sms_config = {
                        'provider': 'nexmo',
                        'api_key': api_key,
                        'api_secret': api_secret,
                        'from_number': from_number
                    }
                    st.success("✅ Vonage SMS configuration saved!")
    
    # Test SMS configuration
    if st.session_state.sms_config.get('provider'):
        st.subheader("🧪 Test SMS Configuration")
        test_phone = st.text_input("Test Phone Number", placeholder="+255712345678")
        
        if st.button("Send Test SMS"):
            if test_phone:
                success, message = sms_service.send_test_sms(test_phone, st.session_state.sms_config)
                
                if success:
                    st.success("✅ Test SMS sent successfully!")
                    st.info(message)
                else:
                    st.error(f"❌ Test SMS failed: {message}")
            else:
                st.warning("Please enter a test phone number.")
    
    st.markdown("---")
    
    # Database management
    st.subheader("🗄️ Database Management")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📊 Export Data", type="secondary"):
            all_loans = db.get_all_loans()
            if not all_loans.empty:
                csv = all_loans.to_csv(index=False)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"microfinance_data_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No data to export.")
    
    with col2:
        if st.button("⚠️ Clear All Data", type="secondary"):
            if st.session_state.get('confirm_clear', False):
                # This would require a more sophisticated approach in production
                st.warning("Feature not implemented for safety. Please manually delete the database file if needed.")
            else:
                st.session_state.confirm_clear = True
                st.warning("Click again to confirm clearing all data. This action cannot be undone!")

if __name__ == "__main__":
    main()