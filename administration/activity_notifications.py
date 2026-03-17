"""
Activity Notification System
Sends email notifications to admin about all user activities on the website.
"""

from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

# Admin notification email
ADMIN_NOTIFICATION_EMAIL = 'aditya@eagleincloud.io'


def send_activity_notification(action_type, user, details=None, request=None):
    """
    Send email notification about user activity to admin.
    
    Args:
        action_type: Type of action (e.g., 'registration', 'profile_created', 'payment_submitted')
        user: User object who performed the action
        details: Dictionary with additional details about the action
        request: HTTP request object (optional, for getting site domain)
    """
    try:
        # Get site domain
        site_domain = 'saryuparivar.com'
        if request:
            site_domain = request.get_host()
        
        # Build subject
        subject = f"🔔 Website Activity: {action_type.replace('_', ' ').title()}"
        
        # Build email body
        user_info = f"User: {user.show_username() if hasattr(user, 'show_username') else user.username}"
        if hasattr(user, 'email') and user.email:
            user_info += f" ({user.email})"
        if hasattr(user, 'phone_number') and user.phone_number:
            user_info += f" | Phone: {user.phone_number}"
        
        message_lines = [
            f"New activity detected on Saryu Parivar website:",
            "",
            f"Action: {action_type.replace('_', ' ').title()}",
            f"{user_info}",
            f"Time: {timezone.now().strftime('%Y-%m-%d %H:%M:%S IST')}",
            ""
        ]
        
        # Add action-specific details
        if details:
            message_lines.append("Details:")
            for key, value in details.items():
                if value:  # Only include non-empty values
                    key_display = key.replace('_', ' ').title()
                    message_lines.append(f"  • {key_display}: {value}")
            message_lines.append("")
        
        # Add admin panel link
        admin_url = f"http{'s' if request and request.is_secure() else ''}://{site_domain}/admin/"
        message_lines.extend([
            f"View in Admin Panel: {admin_url}",
            "",
            "---",
            "This is an automated notification from Saryu Parivar website."
        ])
        
        message = "\n".join(message_lines)
        
        # Send email
        try:
            result = send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[ADMIN_NOTIFICATION_EMAIL],
                fail_silently=False,
            )
            
            if result:
                logger.info(f"✅ Activity notification sent successfully: {action_type} by {user.show_username() if hasattr(user, 'show_username') else user.username}")
                print(f"✅ Email sent to {ADMIN_NOTIFICATION_EMAIL} for action: {action_type}")
            else:
                logger.warning(f"⚠️ Email send returned False: {action_type}")
                print(f"⚠️ Email send returned False for action: {action_type}")
        except Exception as email_error:
            logger.error(f"❌ Email sending failed: {email_error}", exc_info=True)
            print(f"❌ Email sending failed: {email_error}")
            print(f"   From: {settings.DEFAULT_FROM_EMAIL}")
            print(f"   To: {ADMIN_NOTIFICATION_EMAIL}")
            print(f"   Subject: {subject}")
            # Re-raise to be caught by outer exception handler
            raise
        
    except Exception as e:
        logger.error(f"Failed to send activity notification: {e}", exc_info=True)
        print(f"❌ Activity notification error: {e}")
        import traceback
        traceback.print_exc()
        # Don't raise exception - we don't want to break user flow if email fails

