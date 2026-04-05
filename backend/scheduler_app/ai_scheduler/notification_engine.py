# backend/scheduler_app/ai_scheduler/notification_engine.py

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any, Union
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import requests
import json
import re
import logging
from django.conf import settings
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


class NotificationEngine:
    def __init__(self, smtp_config: Optional[Dict] = None, sms_api_config: Optional[Dict] = None):
        self.smtp_config = smtp_config or {
            'server': getattr(settings, 'EMAIL_HOST', 'smtp.gmail.com'),
            'port': getattr(settings, 'EMAIL_PORT', 587),
            'username': getattr(settings, 'EMAIL_HOST_USER', ''),
            'password': getattr(settings, 'EMAIL_HOST_PASSWORD', ''),
            'use_tls': getattr(settings, 'EMAIL_USE_TLS', True)
        }
        self.sms_api_config = sms_api_config or {
            'api_key': getattr(settings, 'AFRICASTALKING_API_KEY', ''),
            'username': getattr(settings, 'AFRICASTALKING_USERNAME', 'sandbox'),
            'sender_id': getattr(settings, 'AFRICASTALKING_SENDER_ID', None),  # None uses default sender
            'api_url': 'https://api.africastalking.com/version1/messaging'
        }
        self.from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', self.smtp_config['username'])

    def send_email(self, to_email: str, subject: str, body: str,
                   html_body: Optional[str] = None, attachments: Optional[List[Dict]] = None) -> Tuple[bool, str]:
        """Send email notification with error handling"""
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[University of Embu] {subject}"
            msg['From'] = self.from_email
            msg['To'] = to_email

            part1 = MIMEText(body, 'plain')
            msg.attach(part1)

            if html_body:
                part2 = MIMEText(html_body, 'html')
                msg.attach(part2)

            if attachments:
                for attachment in attachments:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.get('content', b''))
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename="{attachment.get("filename", "file")}"'
                    )
                    msg.attach(part)

            with smtplib.SMTP(self.smtp_config['server'], self.smtp_config['port']) as server:
                if self.smtp_config.get('use_tls', True):
                    server.starttls()
                if self.smtp_config['username'] and self.smtp_config['password']:
                    server.login(self.smtp_config['username'], self.smtp_config['password'])
                server.send_message(msg)

            logger.info(f"Email sent successfully to {to_email}")
            return True, "Email sent successfully"

        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"Email authentication failed: {e}")
            return False, f"Email authentication failed: {str(e)}"
        except smtplib.SMTPException as e:
            logger.error(f"Email sending failed: {e}")
            return False, f"Email sending failed: {str(e)}"
        except Exception as e:
            logger.error(f"Unexpected error sending email: {e}")
            return False, f"Unexpected error: {str(e)}"

    def send_sms(self, to_phone: str, message: str) -> Tuple[bool, str]:
        """
        Send SMS using Africa's Talking API.
        Handles sandbox mode automatically (username 'sandbox').
        """
        try:
            # Clean and format phone number
            to_phone = self.clean_phone_number(to_phone)
            if not to_phone:
                return False, "Invalid phone number (empty after cleaning)"

            # Ensure number is in international format for Africa's Talking
            if not to_phone.startswith('+'):
                # If it starts with 0, replace with +254
                if to_phone.startswith('0'):
                    to_phone = '+254' + to_phone[1:]
                elif to_phone.startswith('254'):
                    to_phone = '+' + to_phone
                else:
                    # Assume local number missing country code, prepend +254
                    to_phone = '+254' + to_phone

            headers = {
                'ApiKey': self.sms_api_config['api_key'],
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json'
            }

            data = {
                'username': self.sms_api_config['username'],
                'to': to_phone,
                'message': f"[UniEmbu] {message}"
            }
            # Only add 'from' parameter if sender_id is provided and not None
            if self.sms_api_config.get('sender_id'):
                data['from'] = self.sms_api_config['sender_id']

            response = requests.post(
                self.sms_api_config['api_url'],
                headers=headers,
                data=data,
                timeout=30
            )

            if response.status_code == 201:
                result = response.json()
                recipients = result.get('SMSMessageData', {}).get('Recipients', [])
                if recipients and recipients[0].get('status') == 'Success':
                    logger.info(f"SMS sent successfully to {to_phone}")
                    return True, "SMS sent successfully"
                else:
                    error_msg = result.get('SMSMessageData', {}).get('Message', 'Unknown error')
                    logger.error(f"SMS delivery failed: {error_msg}")
                    return False, f"SMS delivery failed: {error_msg}"
            else:
                logger.error(f"SMS API error: {response.status_code} - {response.text}")
                return False, f"SMS API error: {response.status_code}"

        except requests.exceptions.Timeout:
            logger.error("SMS sending timeout")
            return False, "SMS sending timeout"
        except requests.exceptions.RequestException as e:
            logger.error(f"SMS network error: {e}")
            return False, f"SMS network error: {str(e)}"
        except Exception as e:
            logger.error(f"Unexpected error sending SMS: {e}")
            return False, f"Unexpected error: {str(e)}"

    def clean_phone_number(self, phone: str) -> str:
        """Clean phone number: keep only digits and plus sign, then format."""
        if not phone:
            return ""
        # Remove all non-digit characters except plus
        cleaned = ''.join(c for c in phone if c.isdigit() or c == '+')
        # If it starts with '0', remove it (we'll add country code later)
        if cleaned.startswith('0'):
            cleaned = cleaned[1:]
        # Ensure it has at least 9 digits after removing country code
        if len(cleaned) < 9:
            return ""
        return cleaned

    def send_push_notification(self, user_id: str, title: str, message: str,
                               data: Optional[Dict] = None) -> Tuple[bool, str]:
        """Send push notification (placeholder for Firebase/Expo)"""
        try:
            logger.info(f"Push notification would be sent to user {user_id}: {title}")
            data = data or {}
            return True, "Push notification simulated (not implemented)"
        except Exception as e:
            logger.error(f"Push notification error: {e}")
            return False, str(e)

    # -------------------- GENERATOR METHODS (unchanged) --------------------
    def generate_welcome_notification(self, user_data: Dict) -> Dict[str, str]:
        full_name = f"{user_data.get('first_name', '')} {user_data.get('last_name', '')}".strip()
        email = user_data.get('email', '')
        role = user_data.get('role', 'student').capitalize()

        plain_message = f"""Dear {full_name if full_name else email},

Welcome to the University of Embu Timetable System.
Your account has been created successfully.

Role: {role}
Username: {email}

Please login to access the system.

Best regards,
University Timetable Team"""

        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .header {{ background-color: #002147; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>University of Embu</h1>
                <h2>Welcome to the Timetable System</h2>
            </div>
            <div class="content">
                <p>Dear {full_name if full_name else email},</p>
                <p>Welcome to the University of Embu Timetable System.<br>
                Your account has been created successfully.</p>
                <p><strong>Role:</strong> {role}<br>
                <strong>Username:</strong> {email}</p>
                <p>Please <a href="{settings.FRONTEND_URL}/login">login</a> to access the system.</p>
            </div>
            <div class="footer">
                <p>Best regards,<br>University Timetable Team</p>
                <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        sms_message = f"Welcome to University of Embu Timetable System. Your account has been created. Username: {email}"
        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': "Welcome to University Timetable System"
        }

    def generate_class_reminder(self, timetable_slot: Dict, user_type: str,
                                template_name: Optional[str] = None) -> Dict[str, str]:
        time_display = timetable_slot.get('time_slot', '').replace('-', ' to ')
        day_display = timetable_slot.get('day', '').title()

        if user_type == 'student':
            plain_message = f"""UNIVERSITY OF EMBU - CLASS REMINDER

Course: {timetable_slot.get('unit_name', 'N/A')} ({timetable_slot.get('unit_code', 'N/A')})
Lecturer: {timetable_slot.get('lecturer_name', 'N/A')}
Time: {day_display}, {time_display}
Venue: {timetable_slot.get('venue_name', 'N/A')}
Week: {timetable_slot.get('week', 'N/A')}
Topic: {timetable_slot.get('topic', 'To be announced')}

Please be punctual and bring your learning materials.
"""
            html_message = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                    .header {{ background-color: #002147; color: white; padding: 20px; text-align: center; }}
                    .content {{ padding: 20px; }}
                    .class-details {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; }}
                    .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>University of Embu</h1>
                    <h2>Class Reminder</h2>
                </div>
                <div class="content">
                    <h3>Upcoming Class</h3>
                    <div class="class-details">
                        <p><strong>Course:</strong> {timetable_slot.get('unit_name', 'N/A')} ({timetable_slot.get('unit_code', 'N/A')})</p>
                        <p><strong>Lecturer:</strong> {timetable_slot.get('lecturer_name', 'N/A')}</p>
                        <p><strong>Time:</strong> {day_display}, {time_display}</p>
                        <p><strong>Venue:</strong> {timetable_slot.get('venue_name', 'N/A')}</p>
                        <p><strong>Week:</strong> {timetable_slot.get('week', 'N/A')}</p>
                        <p><strong>Topic:</strong> {timetable_slot.get('topic', 'To be announced')}</p>
                    </div>
                    <p>Please be punctual and bring your learning materials.</p>
                </div>
                <div class="footer">
                    <p>This is an automated message from the University Timetable System.</p>
                    <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
                </div>
            </body>
            </html>
            """
            sms_message = f"Class Reminder: {timetable_slot.get('unit_code', 'N/A')} at {time_display} in {timetable_slot.get('venue_name', 'N/A')}. Week {timetable_slot.get('week', 'N/A')}. Topic: {timetable_slot.get('topic', 'TBA')}"
        else:  # lecturer
            plain_message = f"""UNIVERSITY OF EMBU - TEACHING REMINDER

Unit: {timetable_slot.get('unit_name', 'N/A')} ({timetable_slot.get('unit_code', 'N/A')})
Time: {day_display}, {time_display}
Venue: {timetable_slot.get('venue_name', 'N/A')}
Week: {timetable_slot.get('week', 'N/A')}
Expected Students: {timetable_slot.get('expected_students', 'N/A')}
Topic: {timetable_slot.get('topic', 'Please set topic in system')}

Please prepare your teaching materials and lesson plan.
"""
            html_message = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                    .header {{ background-color: #002147; color: white; padding: 20px; text-align: center; }}
                    .content {{ padding: 20px; }}
                    .class-details {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; }}
                    .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
                    .alert {{ background-color: #fff3cd; border: 1px solid #ffeaa7; padding: 10px; border-radius: 4px; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>University of Embu</h1>
                    <h2>Teaching Reminder</h2>
                </div>
                <div class="content">
                    <h3>Scheduled Teaching Session</h3>
                    <div class="class-details">
                        <p><strong>Unit:</strong> {timetable_slot.get('unit_name', 'N/A')} ({timetable_slot.get('unit_code', 'N/A')})</p>
                        <p><strong>Time:</strong> {day_display}, {time_display}</p>
                        <p><strong>Venue:</strong> {timetable_slot.get('venue_name', 'N/A')}</p>
                        <p><strong>Week:</strong> {timetable_slot.get('week', 'N/A')}</p>
                        <p><strong>Expected Students:</strong> {timetable_slot.get('expected_students', 'N/A')}</p>
                        <p><strong>Topic:</strong> {timetable_slot.get('topic', 'Please set topic in system')}</p>
                    </div>
                    <div class="alert">
                        <p><strong>Reminder:</strong> Please prepare your teaching materials and lesson plan.</p>
                    </div>
                </div>
                <div class="footer">
                    <p>This is an automated message from the University Timetable System.</p>
                    <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
                </div>
            </body>
            </html>
            """
            sms_message = f"Teaching Reminder: {timetable_slot.get('unit_code', 'N/A')} at {time_display} in {timetable_slot.get('venue_name', 'N/A')}. Week {timetable_slot.get('week', 'N/A')}. Set topic if needed."

        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': f"{'Class' if user_type == 'student' else 'Teaching'} Reminder: {timetable_slot.get('unit_code', 'N/A')}"
        }

    def generate_venue_change_notification(self, old_slot: Dict, new_slot: Dict,
                                           reason: Optional[str] = None) -> Dict[str, str]:
        plain_message = f"""UNIVERSITY OF EMBU - VENUE CHANGE ALERT

IMPORTANT: Venue change for your class

Unit: {old_slot.get('unit_name', 'N/A')} ({old_slot.get('unit_code', 'N/A')})
Lecturer: {old_slot.get('lecturer_name', 'N/A')}
Old Venue: {old_slot.get('venue_name', 'N/A')}
New Venue: {new_slot.get('venue_name', 'N/A')}
Time: {old_slot.get('day', '').title()}, {old_slot.get('time_slot', '').replace('-', ' to ')}
Week: {old_slot.get('week', 'N/A')}
Reason: {reason or 'Scheduling conflict'}

Please proceed to the new venue. Apologies for any inconvenience.
"""
        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .header {{ background-color: #dc3545; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .alert-box {{ background-color: #f8d7da; border: 1px solid #f5c6cb; padding: 15px; border-radius: 5px; margin: 20px 0; }}
                .change-details {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; }}
                .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>University of Embu</h1>
                <h2>Venue Change Alert</h2>
            </div>
            <div class="content">
                <div class="alert-box">
                    <h3>⚠️ IMPORTANT: Venue Change</h3>
                    <p>There has been a change in venue for your scheduled class.</p>
                </div>
                
                <div class="change-details">
                    <h4>Class Details</h4>
                    <p><strong>Unit:</strong> {old_slot.get('unit_name', 'N/A')} ({old_slot.get('unit_code', 'N/A')})</p>
                    <p><strong>Lecturer:</strong> {old_slot.get('lecturer_name', 'N/A')}</p>
                    <p><strong>Time:</strong> {old_slot.get('day', '').title()}, {old_slot.get('time_slot', '').replace('-', ' to ')}</p>
                    <p><strong>Week:</strong> {old_slot.get('week', 'N/A')}</p>
                    
                    <h4>Venue Change</h4>
                    <p><strong>Old Venue:</strong> {old_slot.get('venue_name', 'N/A')}</p>
                    <p><strong>New Venue:</strong> <strong style="color: #dc3545;">{new_slot.get('venue_name', 'N/A')}</strong></p>
                    <p><strong>Reason:</strong> {reason or 'Scheduling conflict'}</p>
                </div>
                
                <p><strong>Action Required:</strong> Please proceed to the new venue for your class.</p>
                <p><em>Apologies for any inconvenience caused.</em></p>
            </div>
            <div class="footer">
                <p>This is an automated message from the University Timetable System.</p>
                <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        sms_message = f"VENUE CHANGE: {old_slot.get('unit_code', 'N/A')} moved from {old_slot.get('venue_name', 'N/A')} to {new_slot.get('venue_name', 'N/A')}. Time: {old_slot.get('day', '').title()} {old_slot.get('time_slot', '')}. Week {old_slot.get('week', 'N/A')}"
        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': f"Venue Change: {old_slot.get('unit_code', 'N/A')}"
        }

    def generate_timetable_published_notification(self, timetable: Dict,
                                                  user_type: str) -> Dict[str, str]:
        if user_type == 'student':
            plain_message = f"""UNIVERSITY OF EMBU - NEW TIMETABLE PUBLISHED

A new timetable has been published for your courses.

Timetable: {timetable.get('name', 'N/A')}
Semester: {timetable.get('semester', 'N/A')}
Academic Year: {timetable.get('academic_year', 'N/A')}
Published: {timetable.get('published_at', 'N/A')}

Please review your schedule in the timetable system.
Your classes will begin as per the published schedule.

Access your timetable at: https://timetable.embu.ac.ke
"""
        else:  # lecturer
            plain_message = f"""UNIVERSITY OF EMBU - NEW TIMETABLE PUBLISHED

A new teaching timetable has been published.

Timetable: {timetable.get('name', 'N/A')}
School: {timetable.get('school_name', 'N/A')}
Semester: {timetable.get('semester', 'N/A')}
Academic Year: {timetable.get('academic_year', 'N/A')}
Published: {timetable.get('published_at', 'N/A')}

Please review your teaching schedule and prepare accordingly.
Check for any changes to your assigned classes.

Access the timetable at: https://timetable.embu.ac.ke
"""
        html_message = self.render_html_template('timetable_published.html', {
            'timetable': timetable,
            'user_type': user_type,
            'current_year': datetime.now().year
        })
        sms_message = f"New timetable published: {timetable.get('name', 'N/A')}. Check your schedule."
        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': f"New Timetable Published: {timetable.get('name', 'N/A')}"
        }

    def generate_exam_reminder(self, exam_slot: Dict, user_type: str) -> Dict[str, str]:
        time_display = exam_slot.get('time_slot', '').replace('-', ' to ')
        day_display = exam_slot.get('day', '').title()

        if user_type == 'student':
            plain_message = f"""UNIVERSITY OF EMBU - EXAM REMINDER

UPCOMING EXAMINATION

Unit: {exam_slot.get('unit_name', 'N/A')} ({exam_slot.get('unit_code', 'N/A')})
Exam Type: {exam_slot.get('exam_type', 'Final Examination').upper()}
Date: Week {exam_slot.get('week', 'N/A')}, {day_display}
Time: {time_display}
Venue: {exam_slot.get('venue_name', 'N/A')}
Duration: {exam_slot.get('duration', '3 hours')}

IMPORTANT:
1. Bring your student ID
2. Arrive 30 minutes early
3. No electronic devices allowed
4. Follow all exam regulations

Good luck with your preparation!
"""
        else:  # invigilator
            plain_message = f"""UNIVERSITY OF EMBU - EXAM INVIGILATION REMINDER

UPCOMING EXAMINATION INVIGILATION

Unit: {exam_slot.get('unit_name', 'N/A')} ({exam_slot.get('unit_code', 'N/A')})
Exam Type: {exam_slot.get('exam_type', 'Final Examination').upper()}
Date: Week {exam_slot.get('week', 'N/A')}, {day_display}
Time: {time_display}
Venue: {exam_slot.get('venue_name', 'N/A')}
Duration: {exam_slot.get('duration', '3 hours')}
Expected Students: {exam_slot.get('expected_students', 'N/A')}

INVIGILATOR DUTIES:
1. Arrive 45 minutes early
2. Collect exam papers from department
3. Verify student IDs
4. Distribute answer booklets
5. Monitor throughout exam
6. Collect and secure scripts

Please confirm your availability with the department.
"""
        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .header {{ background-color: #dc3545; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .exam-details {{ background-color: #fff3cd; border: 2px solid #ffc107; padding: 15px; border-radius: 5px; }}
                .important {{ background-color: #f8d7da; border: 1px solid #f5c6cb; padding: 15px; border-radius: 5px; margin: 15px 0; }}
                .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>University of Embu</h1>
                <h2>Exam Reminder</h2>
            </div>
            <div class="content">
                <div class="exam-details">
                    <h3>{exam_slot.get('exam_type', 'Final Examination').upper()}</h3>
                    <p><strong>Unit:</strong> {exam_slot.get('unit_name', 'N/A')} ({exam_slot.get('unit_code', 'N/A')})</p>
                    <p><strong>Date:</strong> Week {exam_slot.get('week', 'N/A')}, {day_display}</p>
                    <p><strong>Time:</strong> {time_display}</p>
                    <p><strong>Venue:</strong> {exam_slot.get('venue_name', 'N/A')}</p>
                    <p><strong>Duration:</strong> {exam_slot.get('duration', '3 hours')}</p>
                </div>
                
                <div class="important">
                    <h4>IMPORTANT REMINDERS:</h4>
                    {'<p>1. Bring your student ID<br>2. Arrive 30 minutes early<br>3. No electronic devices allowed<br>4. Follow all exam regulations</p>' if user_type == 'student' else '<p>1. Arrive 45 minutes early<br>2. Collect exam papers<br>3. Verify student IDs<br>4. Monitor throughout exam</p>'}
                </div>
                
                <p>{'Good luck with your preparation!' if user_type == 'student' else 'Please confirm your availability with the department.'}</p>
            </div>
            <div class="footer">
                <p>This is an automated message from the University Timetable System.</p>
                <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        sms_message = f"EXAM REMINDER: {exam_slot.get('unit_code', 'N/A')} on {day_display} at {time_display} in {exam_slot.get('venue_name', 'N/A')}. Week {exam_slot.get('week', 'N/A')}"
        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': f"Exam Reminder: {exam_slot.get('unit_code', 'N/A')}"
        }

    def generate_system_alert(self, alert_type: str, message: str,
                              details: Optional[Dict] = None) -> Dict[str, str]:
        alert_titles = {
            'maintenance': 'System Maintenance',
            'outage': 'System Outage',
            'update': 'System Update',
            'security': 'Security Alert',
            'general': 'System Notification'
        }
        title = alert_titles.get(alert_type, 'System Alert')
        details_dict = details or {}
        plain_message = f"""UNIVERSITY OF EMBU - {title.upper()}

{message}

{f'Details: {json.dumps(details_dict, indent=2)}' if details_dict else ''}

This is an automated system notification.
Please contact support if you need assistance.

IT Support: itsupport@embu.ac.ke
Timetable Help: timetable@embu.ac.ke
"""
        details_html = f'<pre>{json.dumps(details_dict, indent=2)}</pre>' if details_dict else ''
        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .header {{ background-color: {'#ffc107' if alert_type == 'maintenance' else '#dc3545' if alert_type == 'outage' else '#17a2b8'}; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .alert-box {{ background-color: {'#fff3cd' if alert_type == 'maintenance' else '#f8d7da' if alert_type == 'outage' else '#d1ecf1'}; border: 1px solid {'#ffeaa7' if alert_type == 'maintenance' else '#f5c6cb' if alert_type == 'outage' else '#bee5eb'}; padding: 15px; border-radius: 5px; }}
                .details {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin-top: 15px; }}
                .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
                .contact {{ background-color: #e9ecef; padding: 10px; border-radius: 4px; margin-top: 15px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>University of Embu</h1>
                <h2>{title}</h2>
            </div>
            <div class="content">
                <div class="alert-box">
                    <p>{message}</p>
                </div>
                
                {f'<div class="details"><h4>Details:</h4>{details_html}</div>' if details_dict else ''}
                
                <div class="contact">
                    <h4>Contact Support:</h4>
                    <p><strong>IT Support:</strong> itsupport@embu.ac.ke</p>
                    <p><strong>Timetable Help:</strong> timetable@embu.ac.ke</p>
                </div>
                
                <p><em>This is an automated system notification.</em></p>
            </div>
            <div class="footer">
                <p>This is an automated message from the University Timetable System.</p>
                <p>© {datetime.now().year} University of Embu. All rights reserved.</p>
            </div>
        </body>
        </html>
        """
        sms_message = f"SYSTEM ALERT: {message[:100]}{'...' if len(message) > 100 else ''}"
        return {
            'plain': plain_message,
            'html': html_message,
            'sms': sms_message,
            'subject': f"{title}: University Timetable System"
        }

    # -------------------- SCHEDULING & UTILITY METHODS --------------------
    def schedule_daily_reminders(self, timetable_slots: List[Dict],
                                 users: List[Dict]) -> List[Dict]:
        tomorrow = datetime.now() + timedelta(days=1)
        tomorrow_day = tomorrow.strftime('%A').lower()
        current_week = self.get_current_week()

        tomorrow_classes = [
            slot for slot in timetable_slots
            if slot.get('day') == tomorrow_day and slot.get('week') == current_week
        ]

        notifications = []
        for slot in tomorrow_classes:
            unit_students = self.get_students_for_unit(slot.get('unit_id', ''))
            for student in unit_students:
                if student.get('receive_morning_reminder', True):
                    message = self.generate_class_reminder(slot, 'student')
                    scheduled_time = datetime(
                        tomorrow.year, tomorrow.month, tomorrow.day, 6, 0, 0
                    )
                    notifications.append({
                        'user_id': student.get('user_id', ''),
                        'phone': student.get('phone'),
                        'email': student.get('email'),
                        'message': message,
                        'type': 'morning_reminder',
                        'channel': 'sms' if student.get('phone') else 'email',
                        'scheduled_time': scheduled_time,
                        'data': {
                            'slot_id': slot.get('slot_id'),
                            'unit_id': slot.get('unit_id'),
                            'unit_code': slot.get('unit_code')
                        }
                    })

            lecturer = self.get_lecturer_details(slot.get('lecturer_id', ''))
            if lecturer and lecturer.get('receive_morning_reminder', True):
                message = self.generate_class_reminder(slot, 'lecturer')
                scheduled_time = datetime(
                    tomorrow.year, tomorrow.month, tomorrow.day, 6, 0, 0
                )
                notifications.append({
                    'user_id': lecturer.get('user_id', ''),
                    'phone': lecturer.get('phone'),
                    'email': lecturer.get('email'),
                    'message': message,
                    'type': 'morning_reminder',
                    'channel': 'email',
                    'scheduled_time': scheduled_time,
                    'data': {
                        'slot_id': slot.get('slot_id'),
                        'unit_id': slot.get('unit_id')
                    }
                })

        return notifications

    def schedule_pre_class_reminders(self, timetable_slots: List[Dict]) -> List[Dict]:
        notifications = []
        current_time = datetime.now()
        reminder_time = current_time + timedelta(minutes=15)

        current_day = current_time.strftime('%A').lower()
        current_hour = current_time.hour

        time_slot_map = {
            7: '07:00-09:00',
            9: '09:00-11:00',
            11: '11:00-13:00',
            13: '13:00-15:00',
            15: '15:00-17:00',
            17: '17:00-19:00'
        }

        current_time_slot = None
        for hour, slot in time_slot_map.items():
            if hour <= current_hour < hour + 2:
                current_time_slot = slot
                break

        if not current_time_slot:
            return notifications

        current_week = self.get_current_week()
        upcoming_slots = [
            slot for slot in timetable_slots
            if slot.get('day') == current_day
            and slot.get('time_slot') == current_time_slot
            and slot.get('week') == current_week
        ]

        for slot in upcoming_slots:
            unit_students = self.get_students_for_unit(slot.get('unit_id', ''))
            for student in unit_students:
                if student.get('receive_pre_class_reminder', True):
                    message_data = self.generate_class_reminder(slot, 'student')
                    urgent_message = f"URGENT: Class starts in 15 minutes!\n\n{message_data.get('plain', '')}"
                    notifications.append({
                        'user_id': student.get('user_id', ''),
                        'phone': student.get('phone'),
                        'email': student.get('email'),
                        'message': urgent_message,
                        'type': 'pre_class_reminder',
                        'channel': 'sms' if student.get('phone') else 'email',
                        'scheduled_time': current_time,
                        'data': {
                            'slot_id': slot.get('slot_id'),
                            'unit_id': slot.get('unit_id'),
                            'urgent': True
                        }
                    })

        return notifications

    def get_students_for_unit(self, unit_id: str) -> List[Dict]:
        # This would query the database; for now, return empty list
        return []

    def get_lecturer_details(self, lecturer_id: str) -> Dict:
        # This would query the database; for now, return empty dict
        return {}

    def get_current_week(self) -> int:
        semester_start = datetime(datetime.now().year, 1, 8)
        if datetime.now() < semester_start:
            semester_start = datetime(datetime.now().year - 1, 1, 8)
        current_date = datetime.now()
        week_number = ((current_date - semester_start).days // 7) + 1
        return max(1, min(week_number, 14))

    def parse_time_slot(self, time_slot: str) -> datetime:
        try:
            start_time = time_slot.split('-')[0]
            return datetime.strptime(start_time, '%H:%M')
        except (ValueError, IndexError):
            return datetime.strptime('07:00', '%H:%M')

    def render_html_template(self, template_name: str, context: Dict) -> str:
        try:
            return render_to_string(f'emails/{template_name}', context)
        except Exception:
            return f"""
            <!DOCTYPE html>
            <html>
            <body>
                <h1>{context.get('title', 'University of Embu')}</h1>
                <p>{context.get('message', 'Notification')}</p>
            </body>
            </html>
            """

    def send_multichannel_notification(self, user: Dict, notification_data: Dict) -> Dict:
        results = {
            'email': {'sent': False, 'error': None},
            'sms': {'sent': False, 'error': None},
            'push': {'sent': False, 'error': None}
        }

        if user.get('receive_email', True) and user.get('email'):
            email_success, email_error = self.send_email(
                user['email'],
                notification_data.get('subject', 'Notification'),
                notification_data.get('plain', ''),
                notification_data.get('html')
            )
            results['email']['sent'] = email_success
            results['email']['error'] = email_error

        if user.get('receive_sms', True) and user.get('phone'):
            sms_success, sms_error = self.send_sms(
                user['phone'],
                notification_data.get('sms', notification_data.get('plain', ''))
            )
            results['sms']['sent'] = sms_success
            results['sms']['error'] = sms_error

        if user.get('receive_push', False) and user.get('fcm_token'):
            push_success, push_error = self.send_push_notification(
                user.get('user_id', ''),
                notification_data.get('subject', 'Notification'),
                notification_data.get('plain', ''),
                notification_data.get('data', {})
            )
            results['push']['sent'] = push_success
            results['push']['error'] = push_error

        return results

    def validate_phone_number(self, phone: str) -> bool:
        if not phone:
            return False
        digits = re.sub(r'\D', '', phone)
        if len(digits) < 10 or len(digits) > 15:
            return False
        if phone.startswith('+254') or phone.startswith('254') or phone.startswith('0'):
            local = re.sub(r'^(\+?254|0)', '', phone)
            return len(local) == 9 and bool(local) and local[0] in ['1', '7']
        return True

    def get_delivery_report(self, notification_id: str) -> Dict:
        return {
            'notification_id': notification_id,
            'status': 'delivered',
            'delivery_time': datetime.now().isoformat(),
            'channels': {
                'email': {'delivered': True, 'opened': False},
                'sms': {'delivered': True, 'read': True}
            }
        }

    def batch_send_notifications(self, users: List[Dict],
                                  notification_data: Dict) -> Dict:
        results = {
            'total': len(users),
            'successful': 0,
            'failed': 0,
            'details': []
        }
        for user in users:
            try:
                channel_results = self.send_multichannel_notification(user, notification_data)
                success = any(result.get('sent', False) for result in channel_results.values())
                if success:
                    results['successful'] += 1
                else:
                    results['failed'] += 1
                results['details'].append({
                    'user_id': user.get('user_id', 'unknown'),
                    'success': success,
                    'channels': channel_results
                })
            except Exception as e:
                results['failed'] += 1
                results['details'].append({
                    'user_id': user.get('user_id', 'unknown'),
                    'success': False,
                    'error': str(e)
                })
        return results