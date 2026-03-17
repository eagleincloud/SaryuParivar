"""
Django Management Command: Daily User Summary
Sends a daily summary email with CSV of all users and their payment status.
"""

import csv
import io
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.core.mail import EmailMessage
from django.conf import settings
from django.utils import timezone
from django.db.models import Q, Count, Sum
from administration import models as admin_models
import logging

logger = logging.getLogger(__name__)

ADMIN_EMAIL = 'aditya@eagleincloud.io'


class Command(BaseCommand):
    help = 'Send daily summary email with user details and payment status'

    def add_arguments(self, parser):
        parser.add_argument(
            '--date',
            type=str,
            help='Date to generate summary for (YYYY-MM-DD). Defaults to yesterday.',
        )

    def handle(self, *args, **options):
        """Generate and send daily summary"""
        self.stdout.write("="*70)
        self.stdout.write("📊 Generating Daily User Summary")
        self.stdout.write("="*70)
        
        # Determine the date for summary
        if options['date']:
            try:
                summary_date = datetime.strptime(options['date'], '%Y-%m-%d').date()
            except ValueError:
                self.stdout.write(self.style.ERROR(f"Invalid date format: {options['date']}. Use YYYY-MM-DD"))
                return
        else:
            # Default to yesterday
            summary_date = (timezone.now() - timedelta(days=1)).date()
        
        self.stdout.write(f"📅 Summary Date: {summary_date}")
        
        try:
            # Generate CSV
            csv_data = self.generate_user_csv()
            
            # Calculate statistics
            stats = self.calculate_statistics(summary_date)
            
            # Send email
            success = self.send_summary_email(csv_data, stats, summary_date)
            
            if success:
                self.stdout.write(self.style.SUCCESS("\n✅ Daily summary email sent successfully!"))
                self.stdout.write(f"   📧 Sent to: {ADMIN_EMAIL}")
            else:
                self.stdout.write(self.style.ERROR("\n❌ Failed to send daily summary email"))
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"\n❌ Error generating daily summary: {e}"))
            logger.error(f"Error in send_daily_summary command: {e}", exc_info=True)
            raise

    def generate_user_csv(self):
        """Generate CSV with all user details and payment status"""
        self.stdout.write("\n📝 Generating CSV with user data...")
        
        # Create in-memory CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        headers = [
            'User ID',
            'Username',
            'First Name',
            'Last Name',
            'Father Name',
            'Email',
            'Phone Number',
            'Native Village',
            'District',
            'Tehsil',
            'Current Address',
            'Business Address',
            'Business Phone',
            'Payment Done',
            'Payment Status',
            'Latest Transaction ID',
            'Latest Transaction Amount',
            'Latest Transaction Date',
            'Subscription Start Date',
            'Subscription End Date',
            'Account Created Date',
            'Last Login Date',
            'Is Active',
            'Is Staff',
            'Is Superuser',
        ]
        writer.writerow(headers)
        
        # Get all users
        users = admin_models.CustomUser.objects.all().order_by('-date_joined')
        
        user_count = 0
        for user in users:
            # Get latest payment transaction
            latest_transaction = admin_models.PaymentTransaction.objects.filter(
                user=user
            ).order_by('-created_at').first()
            
            # Get payment status
            payment_status = 'No Transaction'
            transaction_id = ''
            transaction_amount = ''
            transaction_date = ''
            subscription_start = ''
            subscription_end = ''
            
            if latest_transaction:
                payment_status = latest_transaction.payment_status
                transaction_id = latest_transaction.transaction_id or ''
                transaction_amount = str(latest_transaction.amount)
                transaction_date = latest_transaction.created_at.strftime('%Y-%m-%d %H:%M:%S') if latest_transaction.created_at else ''
                subscription_start = latest_transaction.subscription_start_date.strftime('%Y-%m-%d') if latest_transaction.subscription_start_date else ''
                subscription_end = latest_transaction.subscription_end_date.strftime('%Y-%m-%d') if latest_transaction.subscription_end_date else ''
            
            # Get last login (if available)
            last_login = user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else 'Never'
            
            # Write user row
            row = [
                user.id,
                user.username,
                user.first_name or '',
                user.last_name or '',
                user.father_name or '',
                user.email or '',
                user.phone_number or '',
                user.native_village or '',
                user.district or '',
                user.tehsil or '',
                user.current_address or '',
                user.business_address or '',
                user.business_phone_number or '',
                'Yes' if user.payment_done else 'No',
                payment_status,
                transaction_id,
                transaction_amount,
                transaction_date,
                subscription_start,
                subscription_end,
                user.date_joined.strftime('%Y-%m-%d %H:%M:%S') if user.date_joined else '',
                last_login,
                'Yes' if user.is_active else 'No',
                'Yes' if user.is_staff else 'No',
                'Yes' if user.is_superuser else 'No',
            ]
            writer.writerow(row)
            user_count += 1
        
        self.stdout.write(f"   ✅ CSV generated with {user_count} users")
        return output.getvalue()

    def calculate_statistics(self, summary_date):
        """Calculate statistics for the summary date"""
        self.stdout.write("\n📊 Calculating statistics...")
        
        # Date range for "today" (the summary date)
        start_of_day = timezone.make_aware(datetime.combine(summary_date, datetime.min.time()))
        end_of_day = timezone.make_aware(datetime.combine(summary_date, datetime.max.time()))
        
        # Total users
        total_users = admin_models.CustomUser.objects.count()
        
        # New users today
        new_users_today = admin_models.CustomUser.objects.filter(
            date_joined__date=summary_date
        ).count()
        
        # Users with payment done
        users_with_payment = admin_models.CustomUser.objects.filter(payment_done=True).count()
        
        # Users without payment
        users_without_payment = admin_models.CustomUser.objects.filter(payment_done=False).count()
        
        # Payment transactions by status
        pending_payments = admin_models.PaymentTransaction.objects.filter(
            payment_status='pending'
        ).count()
        
        completed_payments = admin_models.PaymentTransaction.objects.filter(
            payment_status='completed'
        ).count()
        
        failed_payments = admin_models.PaymentTransaction.objects.filter(
            payment_status='failed'
        ).count()
        
        rejected_payments = admin_models.PaymentTransaction.objects.filter(
            payment_status='rejected'
        ).count()
        
        # New transactions today
        new_transactions_today = admin_models.PaymentTransaction.objects.filter(
            created_at__date=summary_date
        ).count()
        
        # Completed transactions today
        completed_today = admin_models.PaymentTransaction.objects.filter(
            payment_status='completed',
            verified_at__date=summary_date
        ).count()
        
        # Total revenue (sum of completed transactions)
        total_revenue = admin_models.PaymentTransaction.objects.filter(
            payment_status='completed'
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        # Revenue today
        revenue_today = admin_models.PaymentTransaction.objects.filter(
            payment_status='completed',
            verified_at__date=summary_date
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        stats = {
            'summary_date': summary_date.strftime('%Y-%m-%d'),
            'total_users': total_users,
            'new_users_today': new_users_today,
            'users_with_payment': users_with_payment,
            'users_without_payment': users_without_payment,
            'pending_payments': pending_payments,
            'completed_payments': completed_payments,
            'failed_payments': failed_payments,
            'rejected_payments': rejected_payments,
            'new_transactions_today': new_transactions_today,
            'completed_today': completed_today,
            'total_revenue': float(total_revenue),
            'revenue_today': float(revenue_today),
        }
        
        self.stdout.write(f"   ✅ Statistics calculated")
        return stats

    def send_summary_email(self, csv_data, stats, summary_date):
        """Send daily summary email with CSV attachment"""
        self.stdout.write("\n📧 Sending daily summary email...")
        
        try:
            # Build email subject
            subject = f"📊 Daily Summary - {stats['summary_date']} - Saryu Parivar Website"
            
            # Build email body
            body_lines = [
                f"Daily User Summary Report - {stats['summary_date']}",
                "",
                "="*70,
                "📊 SUMMARY STATISTICS",
                "="*70,
                "",
                f"📅 Report Date: {stats['summary_date']}",
                "",
                "👥 USER STATISTICS:",
                f"   • Total Users: {stats['total_users']}",
                f"   • New Users Today: {stats['new_users_today']}",
                f"   • Users with Payment Completed: {stats['users_with_payment']}",
                f"   • Users with Payment Pending: {stats['users_without_payment']}",
                "",
                "💳 PAYMENT STATISTICS:",
                f"   • Pending Payments: {stats['pending_payments']}",
                f"   • Completed Payments: {stats['completed_payments']}",
                f"   • Failed Payments: {stats['failed_payments']}",
                f"   • Rejected Payments: {stats['rejected_payments']}",
                f"   • New Transactions Today: {stats['new_transactions_today']}",
                f"   • Payments Completed Today: {stats['completed_today']}",
                "",
                "💰 REVENUE STATISTICS:",
                f"   • Total Revenue (All Time): ₹{stats['total_revenue']:.2f}",
                f"   • Revenue Today: ₹{stats['revenue_today']:.2f}",
                "",
                "="*70,
                "",
                "📎 ATTACHMENT:",
                "   A CSV file is attached with complete user details including:",
                "   • User information (name, email, phone, address)",
                "   • Payment status and transaction details",
                "   • Subscription dates",
                "   • Account creation and login dates",
                "",
                "="*70,
                "",
                "This is an automated daily summary from Saryu Parivar website.",
                f"Generated at: {timezone.now().strftime('%Y-%m-%d %H:%M:%S IST')}",
            ]
            
            body = "\n".join(body_lines)
            
            # Create email message
            email = EmailMessage(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[ADMIN_EMAIL],
            )
            
            # Attach CSV
            csv_filename = f"user_summary_{stats['summary_date']}.csv"
            email.attach(
                csv_filename,
                csv_data,
                'text/csv'
            )
            
            # Send email
            result = email.send()
            
            if result:
                self.stdout.write(f"   ✅ Email sent successfully to {ADMIN_EMAIL}")
                logger.info(f"Daily summary email sent for {summary_date}")
                return True
            else:
                self.stdout.write(self.style.WARNING("   ⚠️  Email send returned False"))
                return False
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"   ❌ Error sending email: {e}"))
            logger.error(f"Error sending daily summary email: {e}", exc_info=True)
            return False

