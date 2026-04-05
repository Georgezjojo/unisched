# utils/sms.py
import africastalking
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

# Initialize Africa's Talking SDK
username = settings.AFRICASTALKING_USERNAME
api_key = settings.AFRICASTALKING_API_KEY

africastalking.initialize(username, api_key)
sms = africastalking.SMS


def send_sms(phone_number: str, message: str, sender_id: str = None) -> tuple:
    """
    Send an SMS using Africa's Talking.
    Returns (success: bool, response_or_error: str)
    """
    if not phone_number:
        logger.warning("No phone number provided for SMS")
        return False, "No phone number"

    # Format phone number to international format if needed
    # Africa's Talking expects numbers like +2547XXXXXXXX or 07XXXXXXXX
    # We'll assume the number is stored with country code (e.g., +254712345678)
    # If not, we can add basic formatting here.
    phone_number = str(phone_number).strip()
    if not phone_number.startswith('+'):
        # Assume it's a local Kenyan number starting with 07...
        if phone_number.startswith('0'):
            phone_number = '+254' + phone_number[1:]
        elif phone_number.startswith('254'):
            phone_number = '+' + phone_number
        else:
            # Prepend +254 if it's 7... (e.g., 712345678)
            phone_number = '+254' + phone_number

    try:
        sender = sender_id or settings.AFRICASTALKING_SENDER_ID
        # If sender is None, Africa's Talking uses a default sender (e.g., "AFRICASTKNG")
        response = sms.send(message, [phone_number], sender=sender)
        logger.info(f"SMS sent to {phone_number}: {response}")
        # response is a dict with keys: 'SMSMessageData'
        if response and 'SMSMessageData' in response:
            recipients = response['SMSMessageData']['Recipients']
            if recipients and len(recipients) > 0:
                status = recipients[0]['status']
                if status == 'Success':
                    return True, "Sent"
                else:
                    return False, recipients[0].get('status', 'Unknown error')
        return True, "Sent (no detailed response)"
    except Exception as e:
        logger.error(f"Failed to send SMS to {phone_number}: {str(e)}")
        return False, str(e)