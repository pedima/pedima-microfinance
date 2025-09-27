import requests
import streamlit as st
from datetime import datetime

def format_currency_sms(amount):
    """Format amount in Tanzanian Shillings for SMS"""
    return f"TZS {amount:,.0f}"

def send_sms_reminder(phone_number, customer_name, total_amount, due_date, sms_config):
    """Send SMS reminder to customer using various SMS providers"""
    try:
        # Clean phone number (remove spaces, ensure proper format)
        phone = phone_number.strip().replace(" ", "").replace("-", "")
        if not phone.startswith("+"):
            if phone.startswith("0"):
                phone = "+255" + phone[1:]  # Tanzania country code
            elif not phone.startswith("255"):
                phone = "+255" + phone
        
        # Create SMS message
        message = f"""
Dear {customer_name},

This is a reminder that your loan payment is due.

Amount Due: {format_currency_sms(total_amount)}
Due Date: {due_date}

Please make your payment as soon as possible to avoid late fees.

Thank you,
Pedima Microfinance
        """.strip()
        
        provider = sms_config.get('provider', 'twilio')
        
        if provider == 'twilio':
            return send_twilio_sms(phone, message, sms_config)
        elif provider == 'africastalking':
            return send_africastalking_sms(phone, message, sms_config)
        elif provider == 'nexmo':
            return send_nexmo_sms(phone, message, sms_config)
        else:
            return False, f"Unsupported SMS provider: {provider}"
        
    except Exception as e:
        return False, f"Failed to send SMS: {str(e)}"

def send_twilio_sms(phone, message, sms_config):
    """Send SMS using Twilio API"""
    try:
        from twilio.rest import Client
        
        account_sid = sms_config.get('account_sid')
        auth_token = sms_config.get('auth_token')
        from_number = sms_config.get('from_number')
        
        if not all([account_sid, auth_token, from_number]):
            return False, "Missing Twilio configuration"
        
        client = Client(account_sid, auth_token)
        
        message = client.messages.create(
            body=message,
            from_=from_number,
            to=phone
        )
        
        return True, f"SMS sent successfully. SID: {message.sid}"
        
    except Exception as e:
        return False, f"Twilio SMS failed: {str(e)}"

def send_africastalking_sms(phone, message, sms_config):
    """Send SMS using Africa's Talking API"""
    try:
        import africastalking
        
        username = sms_config.get('username')
        api_key = sms_config.get('api_key')
        sender_id = sms_config.get('sender_id', 'PEDIMA')
        
        if not all([username, api_key]):
            return False, "Missing Africa's Talking configuration"
        
        africastalking.initialize(username, api_key)
        sms = africastalking.SMS
        
        response = sms.send(message, [phone], sender_id)
        
        if response['SMSMessageData']['Recipients']:
            recipient = response['SMSMessageData']['Recipients'][0]
            if recipient['status'] == 'Success':
                return True, f"SMS sent successfully. Cost: {recipient['cost']}"
            else:
                return False, f"SMS failed: {recipient['status']}"
        else:
            return False, "No recipients processed"
        
    except Exception as e:
        return False, f"Africa's Talking SMS failed: {str(e)}"

def send_nexmo_sms(phone, message, sms_config):
    """Send SMS using Vonage (Nexmo) API"""
    try:
        import nexmo
        
        api_key = sms_config.get('api_key')
        api_secret = sms_config.get('api_secret')
        from_number = sms_config.get('from_number', 'PEDIMA')
        
        if not all([api_key, api_secret]):
            return False, "Missing Vonage configuration"
        
        client = nexmo.Client(key=api_key, secret=api_secret)
        
        response = client.send_message({
            'from': from_number,
            'to': phone,
            'text': message
        })
        
        if response['messages'][0]['status'] == '0':
            return True, f"SMS sent successfully. Message ID: {response['messages'][0]['message-id']}"
        else:
            return False, f"SMS failed: {response['messages'][0]['error-text']}"
        
    except Exception as e:
        return False, f"Vonage SMS failed: {str(e)}"

def send_bulk_sms_reminders(loans_df, sms_config):
    """Send SMS reminders to multiple customers"""
    results = []
    
    for _, loan in loans_df.iterrows():
        if loan['phone']:
            # Use total_amount if available, otherwise fall back to principal_amount
            amount = loan.get('total_amount', loan.get('principal_amount', loan.get('amount', 0)))
            
            success, message = send_sms_reminder(
                loan['phone'], 
                loan['customer_name'], 
                amount, 
                loan['due_date'], 
                sms_config
            )
            results.append({
                'customer': loan['customer_name'],
                'phone': loan['phone'],
                'success': success,
                'message': message
            })
        else:
            results.append({
                'customer': loan['customer_name'],
                'phone': 'No phone provided',
                'success': False,
                'message': 'No phone number'
            })
    
    return results

def validate_sms_config(sms_config):
    """Validate SMS configuration based on provider"""
    provider = sms_config.get('provider', 'twilio')
    
    if provider == 'twilio':
        required_fields = ['account_sid', 'auth_token', 'from_number']
    elif provider == 'africastalking':
        required_fields = ['username', 'api_key']
    elif provider == 'nexmo':
        required_fields = ['api_key', 'api_secret']
    else:
        return False, f"Unsupported provider: {provider}"
    
    for field in required_fields:
        if not sms_config.get(field):
            return False, f"Missing {field} for {provider}"
    
    return True, "SMS configuration valid"

def get_sms_provider_instructions(provider):
    """Get setup instructions for different SMS providers"""
    instructions = {
        'twilio': """
        **Twilio Setup:**
        1. Sign up at https://www.twilio.com
        2. Get your Account SID and Auth Token from the console
        3. Purchase a phone number or use a trial number
        4. Install: `pip install twilio`
        """,
        'africastalking': """
        **Africa's Talking Setup:**
        1. Sign up at https://africastalking.com
        2. Get your username and API key from the dashboard
        3. Add credits to your account
        4. Install: `pip install africastalking`
        """,
        'nexmo': """
        **Vonage (Nexmo) Setup:**
        1. Sign up at https://www.vonage.com
        2. Get your API key and secret from the dashboard
        3. Add credits to your account
        4. Install: `pip install nexmo`
        """
    }
    
    return instructions.get(provider, "Provider instructions not available")

# Automatic SMS reminder scheduling (for future implementation)
def schedule_automatic_reminders():
    """Schedule automatic SMS reminders (placeholder for cron job or scheduler)"""
    # This would be implemented with a task scheduler like Celery, APScheduler, or cron
    # For now, this is a placeholder function
    pass

def send_test_sms(phone_number, sms_config):
    """Send a test SMS to verify configuration"""
    test_message = f"""
Test SMS from Pedima Microfinance Management System.

If you receive this message, SMS configuration is working correctly.

Sent at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """.strip()
    
    try:
        provider = sms_config.get('provider', 'twilio')
        
        if provider == 'twilio':
            return send_twilio_sms(phone_number, test_message, sms_config)
        elif provider == 'africastalking':
            return send_africastalking_sms(phone_number, test_message, sms_config)
        elif provider == 'nexmo':
            return send_nexmo_sms(phone_number, test_message, sms_config)
        else:
            return False, f"Unsupported SMS provider: {provider}"
            
    except Exception as e:
        return False, f"Test SMS failed: {str(e)}"