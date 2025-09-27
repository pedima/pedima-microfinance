import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import streamlit as st

def format_currency_email(amount):
    """Format amount in Tanzanian Shillings for email"""
    return f"TZS {amount:,.0f}"

def send_email_reminder(to_email, customer_name, total_amount, due_date, smtp_config):
    """Send email reminder to customer"""
    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = smtp_config['email']
        msg['To'] = to_email
        msg['Subject'] = "Loan Repayment Reminder - Pedima Microfinance"
        
        # Email body
        body = f"""
        Dear {customer_name},

        This is a friendly reminder that your loan payment is due.

        Loan Details:
        - Total Amount Due: {format_currency_email(total_amount)}
        - Due Date: {due_date}

        Please make your payment as soon as possible to avoid any late fees.

        If you have already made the payment, please ignore this message.

        Thank you for your business!

        Best regards,
        Pedima Microfinance Team
        """
        
        msg.attach(MIMEText(body, 'plain'))
        
        # Connect to server and send email
        server = smtplib.SMTP(smtp_config['smtp_server'], smtp_config['smtp_port'])
        server.starttls()
        server.login(smtp_config['email'], smtp_config['password'])
        text = msg.as_string()
        server.sendmail(smtp_config['email'], to_email, text)
        server.quit()
        
        return True, "Email sent successfully!"
        
    except Exception as e:
        return False, f"Failed to send email: {str(e)}"

def send_bulk_reminders(loans_df, smtp_config):
    """Send email reminders to multiple customers"""
    results = []
    
    for _, loan in loans_df.iterrows():
        if loan['email']:
            # Use total_amount if available, otherwise fall back to principal_amount or amount
            amount = loan.get('total_amount', loan.get('principal_amount', loan.get('amount', 0)))
            
            success, message = send_email_reminder(
                loan['email'], 
                loan['customer_name'], 
                amount, 
                loan['due_date'], 
                smtp_config
            )
            results.append({
                'customer': loan['customer_name'],
                'email': loan['email'],
                'success': success,
                'message': message
            })
        else:
            results.append({
                'customer': loan['customer_name'],
                'email': 'No email provided',
                'success': False,
                'message': 'No email address'
            })
    
    return results

def validate_smtp_config(smtp_config):
    """Validate SMTP configuration"""
    required_fields = ['email', 'password', 'smtp_server', 'smtp_port']
    
    for field in required_fields:
        if not smtp_config.get(field):
            return False, f"Missing {field}"
    
    return True, "Configuration valid"