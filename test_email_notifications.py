#!/usr/bin/env python
"""
Test Email Notifications Script
Tests if email alerts and notifications are working correctly.
"""

import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Saryupari_Brahmin_Project.settings')
django.setup()

from django.core.mail import send_mail
from django.conf import settings
from administration.activity_notifications import send_activity_notification, ADMIN_NOTIFICATION_EMAIL
from administration import models as admin_models
import logging

logger = logging.getLogger(__name__)

def test_basic_email():
    """Test basic email sending functionality"""
    print("\n" + "="*70)
    print("📧 TEST 1: Basic Email Sending")
    print("="*70)
    
    try:
        print(f"📤 Sending test email from: {settings.DEFAULT_FROM_EMAIL}")
        print(f"📥 To: {ADMIN_NOTIFICATION_EMAIL}")
        print(f"🔧 SMTP Host: {settings.EMAIL_HOST}:{settings.EMAIL_PORT}")
        print(f"🔐 TLS: {settings.EMAIL_USE_TLS}, SSL: {settings.EMAIL_USE_SSL}")
        print(f"👤 User: {settings.EMAIL_HOST_USER}")
        
        result = send_mail(
            subject='🧪 Test Email - Saryu Parivar Website',
            message='This is a test email to verify email configuration is working correctly.\n\nIf you receive this, email notifications are properly configured!',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[ADMIN_NOTIFICATION_EMAIL],
            fail_silently=False,
        )
        
        if result:
            print("✅ SUCCESS: Test email sent successfully!")
            print(f"   Check inbox at: {ADMIN_NOTIFICATION_EMAIL}")
            return True
        else:
            print("❌ FAILED: Email send returned False")
            return False
            
    except Exception as e:
        print(f"❌ ERROR: Failed to send test email")
        print(f"   Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_activity_notification():
    """Test activity notification function"""
    print("\n" + "="*70)
    print("📧 TEST 2: Activity Notification Function")
    print("="*70)
    
    try:
        # Try to get a test user (or create a mock user object)
        test_user = None
        try:
            # Try to get the first user from database
            test_user = admin_models.CustomUser.objects.first()
            if not test_user:
                print("⚠️  No users found in database. Creating mock user for test...")
                # Create a minimal mock user object
                class MockUser:
                    def show_username(self):
                        return "Test User"
                    username = "testuser"
                    email = "test@example.com"
                    phone_number = "1234567890"
                test_user = MockUser()
        except Exception as e:
            print(f"⚠️  Could not get user from database: {e}")
            # Create mock user
            class MockUser:
                def show_username(self):
                    return "Test User"
                username = "testuser"
                email = "test@example.com"
                phone_number = "1234567890"
            test_user = MockUser()
        
        print(f"👤 Using test user: {test_user.show_username()}")
        print(f"📥 Sending notification to: {ADMIN_NOTIFICATION_EMAIL}")
        
        # Test the activity notification function
        send_activity_notification(
            action_type='test_notification',
            user=test_user,
            details={
                'test_field': 'This is a test notification',
                'timestamp': '2025-01-XX XX:XX:XX',
                'status': 'Testing email system',
            },
            request=None
        )
        
        print("✅ SUCCESS: Activity notification function executed!")
        print(f"   Check inbox at: {ADMIN_NOTIFICATION_EMAIL}")
        print("   Subject should be: '🔔 Website Activity: Test Notification'")
        return True
        
    except Exception as e:
        print(f"❌ ERROR: Activity notification test failed")
        print(f"   Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_payment_notification():
    """Test payment-related notification"""
    print("\n" + "="*70)
    print("📧 TEST 3: Payment Notification (Simulated)")
    print("="*70)
    
    try:
        # Get a real user if available
        test_user = admin_models.CustomUser.objects.first()
        if not test_user:
            print("⚠️  No users found. Skipping payment notification test.")
            return None
        
        print(f"👤 Using user: {test_user.show_username()}")
        print(f"📥 Sending to: {ADMIN_NOTIFICATION_EMAIL}")
        
        # Simulate a payment submission notification
        send_activity_notification(
            action_type='payment_submitted',
            user=test_user,
            details={
                'transaction_id': 'TEST-TXN-123456',
                'amount': '₹250.00',
                'payment_proof_uploaded': 'Yes',
                'status': 'pending',
            },
            request=None
        )
        
        print("✅ SUCCESS: Payment notification sent!")
        print(f"   Check inbox at: {ADMIN_NOTIFICATION_EMAIL}")
        return True
        
    except Exception as e:
        print(f"❌ ERROR: Payment notification test failed")
        print(f"   Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all email tests"""
    print("\n" + "="*70)
    print("🧪 EMAIL NOTIFICATION TEST SUITE")
    print("="*70)
    print(f"📧 Admin Email: {ADMIN_NOTIFICATION_EMAIL}")
    print(f"📤 From Email: {settings.DEFAULT_FROM_EMAIL}")
    print(f"🔧 Backend: {settings.EMAIL_BACKEND}")
    print("="*70)
    
    results = []
    
    # Test 1: Basic email
    results.append(("Basic Email", test_basic_email()))
    
    # Test 2: Activity notification
    results.append(("Activity Notification", test_activity_notification()))
    
    # Test 3: Payment notification
    results.append(("Payment Notification", test_payment_notification()))
    
    # Summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED" if result is False else "⚠️  SKIPPED"
        print(f"{status}: {test_name}")
    
    passed = sum(1 for _, r in results if r is True)
    total = sum(1 for _, r in results if r is not None)
    
    print(f"\n📈 Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ All email tests passed! Email notifications are working correctly.")
        print(f"   Please check your inbox at: {ADMIN_NOTIFICATION_EMAIL}")
    else:
        print("\n⚠️  Some tests failed. Please check the error messages above.")
        print("   Common issues:")
        print("   1. Gmail App Password not configured correctly")
        print("   2. SMTP settings incorrect in pod.env")
        print("   3. Firewall blocking SMTP port 587")
        print("   4. Email credentials expired or invalid")
    
    print("="*70 + "\n")


if __name__ == '__main__':
    main()

