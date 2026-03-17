# Python Imports
import json
from django.db.models import Q
from django.contrib import messages
from django.http import JsonResponse
from django.utils.timezone import now
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.views import PasswordResetView, PasswordResetConfirmView, PasswordResetDoneView, PasswordResetCompleteView
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings

# Local Imports
from . import models
from .forms import RegistrationForm, CustomPasswordResetForm, SupportForm
from .activity_notifications import send_activity_notification

def is_mobile_device(request):
    """Detect if the request is from a mobile device"""
    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
    mobile_keywords = ['mobile', 'android', 'iphone', 'ipad', 'ipod', 'blackberry', 'windows phone', 'opera mini']
    return any(keyword in user_agent for keyword in mobile_keywords)

def homepage(request):
    # Check if this is a registration POST - handle it before checking authentication
    # This ensures registration redirect works even if user becomes authenticated during registration
    if request.method == 'POST':
        # Check if it's a registration form (has registration fields)
        if 'first_name' in request.POST or 'phone_number' in request.POST or request.POST.get('form_type') == 'Registration':
            return registration_page(request)
    
    # Check if mobile device first
    is_mobile = is_mobile_device(request)
    
    # Only redirect authenticated users on GET requests (but NOT on mobile - mobile users should see home page)
    if request.user.is_authenticated and not is_mobile:
        if request.user.is_superuser:
            return redirect('/admin/')
        else:
            return redirect('/dashboard/')
    else:
        samaj_gallery_images = models.SamajGallery.objects.all()
        promotions = models.Promotion.objects.filter(
            Q(expires_at__gte=now().date()) | Q(expires_at__isnull=True)
        )
        testimonials = models.Testimonial.objects.all().order_by('-updated_at')[:4]
        # print(promotions.count())
        samaj_event_objs = models.SamajEvent.objects.all().order_by('-date_of_event')[:4]
        samaj_events = [
            {
                'title': samaj_event.title,
                'date_of_event': samaj_event.date_of_event.strftime('%d %b, %Y'),
                'event_date': samaj_event.date_of_event,
                'location': getattr(samaj_event, 'location', 'TBA'),
                'description': getattr(samaj_event, 'remarks', '') or getattr(samaj_event, 'description', ''),
            } for samaj_event in samaj_event_objs
        ]
        # Get active committee members
        committee_members = models.CommitteeMember.objects.filter(is_active=True).order_by('display_order', 'name')
        
        # Get gallery images for mobile
        gallery_images = models.SamajGallery.objects.all()[:12]
        
        # Payment status for mobile template
        payment_done = False
        if request.user.is_authenticated:
            payment_done = getattr(request.user, 'payment_done', False)
        
        # Check if this is a redirect after registration (ONLY show modal if URL parameter exists)
        registration_success = request.GET.get('registration_success') == '1'
        txn_id_from_url = request.GET.get('txn_id')  # Fallback: transaction ID from URL
        
        # Get pending payment info from session ONLY if registration_success is True
        # This prevents modal from showing on every page load
        pending_payment_user_id = None
        pending_payment_transaction_id = None
        payment_transaction = None
        payment_amount = 250.00  # Default amount
        
        if registration_success:
            # Only get session data if this is a redirect after registration
            pending_payment_user_id = request.session.get('pending_payment_user_id')
            pending_payment_transaction_id = request.session.get('pending_payment_transaction_id')
            
            print(f"🔍 Registration success detected - User ID: {pending_payment_user_id}, Transaction ID: {pending_payment_transaction_id}")
            print(f"🔍 Transaction ID from URL: {txn_id_from_url}")
            
            # Try to get transaction from session ID first
            if pending_payment_transaction_id:
                try:
                    payment_transaction = models.PaymentTransaction.objects.get(id=pending_payment_transaction_id)
                    payment_amount = float(payment_transaction.amount)
                    print(f"✅ Payment transaction found: {payment_transaction.transaction_id}, Amount: ₹{payment_amount}")
                except models.PaymentTransaction.DoesNotExist:
                    print(f"⚠️  Payment transaction not found for ID: {pending_payment_transaction_id}")
                    pending_payment_transaction_id = None
            
            # Fallback: Try to get transaction from URL parameter
            if not payment_transaction and txn_id_from_url:
                try:
                    payment_transaction = models.PaymentTransaction.objects.filter(transaction_id=txn_id_from_url).first()
                    if payment_transaction:
                        pending_payment_transaction_id = payment_transaction.id
                        payment_amount = float(payment_transaction.amount)
                        print(f"✅ Payment transaction found from URL: {payment_transaction.transaction_id}, Amount: ₹{payment_amount}")
                except Exception as e:
                    print(f"⚠️  Error getting transaction from URL: {e}")
            
            # If still no transaction, try to get from user
            if not payment_transaction and pending_payment_user_id:
                try:
                    user = models.CustomUser.objects.get(id=pending_payment_user_id)
                    payment_transaction = models.PaymentTransaction.objects.filter(user=user, payment_status='pending').first()
                    if payment_transaction:
                        pending_payment_transaction_id = payment_transaction.id
                        payment_amount = float(payment_transaction.amount)
                        print(f"✅ Payment transaction found from user: {payment_transaction.transaction_id}, Amount: ₹{payment_amount}")
                except Exception as e:
                    print(f"⚠️  Error getting transaction from user: {e}")
            
            if not payment_transaction:
                print(f"⚠️  No payment transaction found - clearing session data")
                # Clear invalid session data
                if 'pending_payment_user_id' in request.session:
                    del request.session['pending_payment_user_id']
                if 'pending_payment_transaction_id' in request.session:
                    del request.session['pending_payment_transaction_id']
                pending_payment_user_id = None
                pending_payment_transaction_id = None
        else:
            # If no registration_success parameter, clear any stale session data
            # This prevents modal from showing on normal page visits
            if 'pending_payment_user_id' in request.session:
                del request.session['pending_payment_user_id']
            if 'pending_payment_transaction_id' in request.session:
                del request.session['pending_payment_transaction_id']
        
        context = {
            'samaj_gallery_images': samaj_gallery_images,
            'samaj_events': samaj_events,
            'promotions': promotions,
            'testimonials': testimonials,
            'committee_members': committee_members,
            'registration_success': registration_success,
            'gallery_images': gallery_images,
            'payment_done': payment_done,
            'user': request.user,
            # Always provide payment variables to prevent template errors
            'payment_amount': None,
            'pending_payment_user_id': None,
            'pending_payment_transaction_id': None,
            'payment_transaction': None,
        }
        
        # Add payment info to context if registration_success is True
        if registration_success:
            context['registration_success'] = True
            context['payment_amount'] = payment_amount
            if pending_payment_user_id:
                context['pending_payment_user_id'] = pending_payment_user_id
            if pending_payment_transaction_id:
                context['pending_payment_transaction_id'] = pending_payment_transaction_id
            if payment_transaction:
                context['payment_transaction'] = payment_transaction
            print(f"✅ Context prepared - registration_success: True, txn_id: {pending_payment_transaction_id}, amount: ₹{payment_amount}")
        
        # Render mobile template for mobile devices, desktop template otherwise
        template_name = 'index-mobile.html' if is_mobile else 'index.html'
        return render(request, template_name, context)


def registration_page(request):
    # Don't redirect authenticated users if this is a POST (they might be registering)
    # Only redirect if it's a GET request from an authenticated user
    if request.method == 'GET' and request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('/admin/')
        else:
            return redirect('/dashboard/')
    
    # Handle POST requests (registration form submission)
    if request.method == 'POST':
        print(f"📝 Registration POST received - User authenticated: {request.user.is_authenticated}")
        try:
            form = RegistrationForm(request.POST, request.FILES)
            if form.is_valid():
                user = form.save(commit=False)
                # Automatically mark all new users as verified/paid going forward
                # so they can access all features without manual payment verification
                user.payment_done = True
                # Password is already set in form.save() via set_password
                user.save()
                print('form saved')
                
                # Auto-login the user after registration
                login(request, user)
                print(f"✅ User auto-logged in: {user.show_username()}")
                
                # Send activity notification
                try:
                    address_parts = []
                    if hasattr(user, 'address') and user.address:
                        address_parts.append(str(user.address))
                    if hasattr(user, 'city') and user.city:
                        address_parts.append(str(user.city))
                    if hasattr(user, 'state') and user.state:
                        address_parts.append(str(user.state))
                    address_str = ', '.join(address_parts) if address_parts else 'Not provided'
                    
                    send_activity_notification(
                        action_type='user_registration',
                        user=user,
                        details={
                            # No longer blocking on payment; user is auto-verified
                            'transaction_id': 'AUTO-VERIFIED',
                            'amount': '₹250.00',
                            'phone_number': user.phone_number if hasattr(user, 'phone_number') else 'N/A',
                            'address': address_str,
                        },
                        request=request
                    )
                except Exception as e:
                    # Log error but don't break registration flow
                    print(f"⚠️ Failed to send activity notification: {e}")
                    import traceback
                    traceback.print_exc()
                
                # Show success message
                messages.success(request, f"Account created successfully! Welcome {user.show_username()}. You now have full access to all features.")
                
                # Ensure session is saved after login
                request.session.save()
                
                print(f"✅ Registration successful - User: {user.show_username()} (auto-verified)")
                
                # Redirect directly to dashboard since payment is no longer required
                from django.http import HttpResponseRedirect
                return HttpResponseRedirect('/dashboard/')
            else:
                print(f"❌ Form validation errors: {form.errors}")
                print(f"❌ Form data received: {list(request.POST.keys())}")
                print(f"❌ Files received: {list(request.FILES.keys()) if request.FILES else 'None'}")
                print(f"❌ POST data values: {dict(request.POST)}")
                
                # Format errors for better display
                error_messages = []
                for field, errors in form.errors.items():
                    # Make field names more user-friendly
                    field_name = field.replace('_', ' ').title()
                    for error in errors:
                        if field == '__all__':
                            error_messages.append(str(error))
                        else:
                            error_messages.append(f"{field_name}: {str(error)}")
                
                error_msg = "Please correct the following errors: " + " | ".join(error_messages)
                print(f"❌ Error message: {error_msg}")
                messages.error(request, error_msg)
                # Return to homepage with error message (will show in modal)
                return redirect('/?registration_error=1')
        except Exception as e:
            print(f"❌ Registration error: {str(e)}")
            import traceback
            traceback.print_exc()
            # Get a user-friendly error message
            error_msg = str(e)
            if 'phone_number' in error_msg.lower() or 'unique' in error_msg.lower():
                error_msg = "This phone number is already registered. Please use a different phone number or try logging in."
            elif 'image' in error_msg.lower() or 'pillow' in error_msg.lower():
                error_msg = "Error processing image. Please upload a valid image file (JPG, PNG) under 5MB."
            else:
                error_msg = f"Registration failed: {error_msg}. Please check all fields and try again."
            
            messages.error(request, error_msg)
            return redirect('/?registration_error=1')
    
    # If GET request and not authenticated, redirect to homepage
    # (This should not happen as homepage handles GET requests)
    return redirect('/')


def login_user(request):
    """Login view using username/phone/email + password"""
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('/admin/')
        else:
            return redirect('/dashboard/')
    
    if request.method == 'POST':
        try:
            username_or_phone_or_email = request.POST.get('username_or_phone', '').strip()
            password = request.POST.get('password', '')
            
            if not username_or_phone_or_email or not password:
                return JsonResponse({
                    'success': False,
                    'message': 'Please provide both username/phone/email and password'
                }, status=400)
            
            # Try to find user by username, phone number, or email
            user = None
            try:
                # Try username first
                user = models.CustomUser.objects.get(username=username_or_phone_or_email, is_active=True)
            except models.CustomUser.DoesNotExist:
                try:
                    # Try phone number
                    user = models.CustomUser.objects.get(phone_number=username_or_phone_or_email, is_active=True)
                except models.CustomUser.DoesNotExist:
                    try:
                        # Try email (case-insensitive) - only if email is not empty
                        if username_or_phone_or_email and '@' in username_or_phone_or_email:
                            user = models.CustomUser.objects.filter(
                                email__iexact=username_or_phone_or_email, 
                                is_active=True
                            ).first()
                    except Exception as e:
                        print(f"Error looking up user by email: {e}")
                        pass
            
            if user:
                # Authenticate with password
                authenticated_user = authenticate(request, username=user.username, password=password)
                if authenticated_user:
                    login(request, authenticated_user)
                    
                    # Check payment status
                    payment_pending = False
                    pending_transaction = models.PaymentTransaction.objects.filter(
                        user=user,
                        payment_status='pending'
                    ).first()
                    if pending_transaction:
                        payment_pending = True
                    
                    return JsonResponse({
                        'success': True,
                        'message': 'Login successful!' + (' Your payment verification is pending.' if payment_pending else ''),
                        'redirect': '/dashboard/',
                        'payment_pending': payment_pending,
                        'payment_done': user.payment_done
                    }, status=200)
                else:
                    return JsonResponse({
                        'success': False,
                        'message': 'Invalid password. Please try again.'
                    }, status=401)
            else:
                return JsonResponse({
                    'success': False,
                    'message': 'User not found. Please check your username/phone/email or register first.'
                }, status=404)
        except Exception as e:
            import traceback
            print(f"Login error: {str(e)}")
            traceback.print_exc()
            return JsonResponse({
                'success': False,
                'message': f'An error occurred during login: {str(e)}. Please try again.'
            }, status=500)
    
    return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)


def send_otp(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('/admin/')
        else:
            return redirect('/dashboard/')
    if request.method == 'POST':
        data = json.loads(request.body)
        phone_number = data.get('phone_number')
        recaptcha_token = data.get('recaptcha_token')  # Firebase reCAPTCHA token
        
        # Check rate limiting
        counter = models.OTPRequestCounter.get_or_create_counter(phone_number)
        
        # Check if blocked
        if counter.is_blocked():
            blocked_until = counter.blocked_until
            if blocked_until:
                from django.utils import timezone
                seconds_remaining = (blocked_until - timezone.now()).total_seconds()
                return JsonResponse({
                    'success': False,
                    'message': f'Too many requests. Please try again in {int(seconds_remaining)} seconds.',
                    'blocked': True,
                    'seconds_remaining': int(seconds_remaining),
                    'request_count': counter.request_count
                }, status=429)
        
        # Check if should block
        if counter.should_block(max_requests=5, time_window_minutes=60):
            blocked_until = counter.blocked_until
            if blocked_until:
                from django.utils import timezone
                seconds_remaining = (blocked_until - timezone.now()).total_seconds()
                return JsonResponse({
                    'success': False,
                    'message': f'Rate limit exceeded. Please try again in {int(seconds_remaining)} seconds.',
                    'blocked': True,
                    'seconds_remaining': int(seconds_remaining),
                    'request_count': counter.request_count
                }, status=429)
        
        user = models.CustomUser.objects.filter(phone_number=phone_number)
        if user.exists():
            user = user.first()
            
            # Increment counter
            counter.increment()
            
            # Get remaining requests
            remaining = counter.get_remaining_requests(max_requests=5)
            
            # Generate and send OTP via backend SMS service
            try:
                otp_obj = models.UserOTP.generate_otp(user)
                return JsonResponse({
                    'success': True, 
                    'message': f'OTP sent successfully to {phone_number}. Please check your phone.',
                    'phone_number': phone_number,
                    'request_count': counter.request_count,
                    'remaining_requests': remaining,
                    'max_requests': 5,
                    'otp_method': 'sms'  # Indicate backend SMS method
                }, status=200)
            except Exception as e:
                print(f"Error generating/sending OTP: {e}")
                return JsonResponse({
                    'success': False,
                    'message': f'Failed to send OTP: {str(e)}. Please try again.',
                    'phone_number': phone_number
                }, status=500)
        else:
            return JsonResponse({'success': False, 'message':'User not found'}, status=404)
    return redirect('/')


def verify_otp(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('/admin/')
        else:
            return redirect('/dashboard/')
    
    if request.method == 'POST':
        # Check if it's Firebase authentication (JSON) or traditional OTP (form data)
        if request.content_type == 'application/json':
            # Firebase authentication
            data = json.loads(request.body)
            id_token = data.get('id_token')
            phone_number = data.get('phone_number')
            
            if not id_token or not phone_number:
                return JsonResponse({'success': False, 'message': 'Missing id_token or phone_number'}, status=400)
            
            # Verify Firebase ID token
            from .firebase_auth import verify_firebase_id_token
            firebase_user = verify_firebase_id_token(id_token)
            
            if firebase_user:
                # Get phone number from Firebase user
                firebase_phone = firebase_user.get('phone_number', '')
                # Remove country code if present
                if firebase_phone.startswith('+91'):
                    firebase_phone = firebase_phone[3:]
                elif firebase_phone.startswith('91'):
                    firebase_phone = firebase_phone[2:]
                
                # Get user from database using the phone number from Firebase or provided phone number
                user = models.CustomUser.objects.filter(phone_number=firebase_phone or phone_number).first()
                if user:
                    # Verify phone number matches (either from Firebase or provided)
                    if firebase_phone == phone_number or not firebase_phone:
                        # Allow login even if payment is pending - they'll see the banner
                        # Check payment status
                        payment_pending = False
                        pending_transaction = models.PaymentTransaction.objects.filter(
                            user=user,
                            payment_status='pending'
                        ).first()
                        if pending_transaction:
                            payment_pending = True
                        login(request, user)
                        return JsonResponse({
                            'success': True,
                            'message': 'Login successful. ' + ('Your payment verification is pending.' if payment_pending else ''),
                            'redirect': '/dashboard/',
                            'payment_pending': payment_pending,
                            'payment_done': user.payment_done
                        }, status=200)
                    else:
                        return JsonResponse({'success': False, 'message': 'Phone number mismatch'}, status=400)
                else:
                    return JsonResponse({'success': False, 'message': 'User not found'}, status=404)
            else:
                return JsonResponse({'success': False, 'message': 'Invalid Firebase token'}, status=400)
        else:
            # Backend SMS OTP verification
            phone_number = request.POST.get('otp_phone_number')
            otp = request.POST.get('otp')
            
            if not phone_number or not otp:
                return JsonResponse({'success': False, 'message': 'Phone number and OTP are required'}, status=400)
            
            user = models.CustomUser.objects.filter(phone_number=phone_number).first()
            if user:
                user_otp_obj = models.UserOTP.objects.filter(
                    user=user,
                    otp_code=otp
                ).order_by('-created_at').first()
                
                if user_otp_obj and not user_otp_obj.is_expired():
                    # Valid OTP - login user
                    login(request, user)
                    user_otp_obj.delete()
                    
                    # Check payment status
                    payment_pending = False
                    pending_transaction = models.PaymentTransaction.objects.filter(
                        user=user,
                        payment_status='pending'
                    ).first()
                    if pending_transaction:
                        payment_pending = True
                    
                    return JsonResponse({
                        'success': True,
                        'message': 'Login successful!' + (' Your payment verification is pending.' if payment_pending else ''),
                        'redirect': '/dashboard/',
                        'payment_pending': payment_pending,
                        'payment_done': user.payment_done
                    }, status=200)
                else:
                    return JsonResponse({'success': False, 'message': 'Invalid or expired OTP. Please request a new OTP.'}, status=400)
            else:
                return JsonResponse({'success': False, 'message': 'User not found'}, status=404)

    return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)


def logout_user(request):
    logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('/')


def payment_page(request):
    from django.core.cache import cache
    from django.db import transaction as db_transaction
    
    # Check if user is authenticated
    if not request.user.is_authenticated:
        messages.error(request, 'Please login to access the payment page.')
        return redirect('/?next=/payment/')
    
    if request.user.is_superuser:
        return redirect('/admin/')
    
    # Cache key for user-specific data
    user_id = request.user.id
    cache_key_prefix = f'payment_page_{user_id}'
    
    # Initialize default values
    username = 'User'
    user_avatar = ''
    payment_transaction = None
    payment_amount = 250.00
    payment_pending = False
    payment_done = False
    
    try:
        # Get username with caching
        username_cache_key = f'{cache_key_prefix}_username'
        username = cache.get(username_cache_key)
        if username is None:
            try:
                username = request.user.show_username()
            except Exception:
                username = request.user.username if hasattr(request.user, 'username') else 'User'
            cache.set(username_cache_key, username, 300)  # Cache for 5 minutes
        
        # Get user avatar with caching and safe access
        avatar_cache_key = f'{cache_key_prefix}_avatar'
        user_avatar = cache.get(avatar_cache_key)
        if user_avatar is None:
            from Saryupari_Brahmin_Project.storages import safe_get_image_url
            user_avatar = safe_get_image_url(getattr(request.user, 'profile_pic', None), default='')
            cache.set(avatar_cache_key, user_avatar, 300)  # Cache for 5 minutes
        
        # Get payment status with caching
        payment_done = getattr(request.user, 'payment_done', False)
        
        # Get payment transaction with caching
        transaction_cache_key = f'{cache_key_prefix}_transaction'
        payment_transaction = cache.get(transaction_cache_key)
        
        if payment_transaction is None:
            # Try to get from session first
            pending_txn_id = request.session.get('pending_payment_transaction_id')
            if pending_txn_id:
                try:
                    payment_transaction = models.PaymentTransaction.objects.get(id=pending_txn_id, user=request.user)
                except models.PaymentTransaction.DoesNotExist:
                    pass
            
            # If not found in session, get from database - prioritize completed transactions
            if not payment_transaction:
                try:
                    if payment_done:
                        payment_transaction = models.PaymentTransaction.objects.filter(
                            user=request.user,
                            payment_status='completed'
                        ).order_by('-verified_at', '-created_at').first()
                    
                    # If no completed transaction, get pending
                    if not payment_transaction:
                        payment_transaction = models.PaymentTransaction.objects.filter(
                            user=request.user,
                            payment_status='pending'
                        ).order_by('-created_at').first()
                except Exception as db_error:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Database error getting payment transaction: {db_error}")
                    payment_transaction = None
            
            # Create new transaction if doesn't exist (only if payment not done)
            if not payment_transaction and not payment_done:
                try:
                    import uuid
                    phone_number = getattr(request.user, 'phone_number', '0000000000')
                    transaction_id = f"TXN{phone_number}{uuid.uuid4().hex[:8].upper()}"
                    with db_transaction.atomic():
                        payment_transaction = models.PaymentTransaction.objects.create(
                            user=request.user,
                            transaction_id=transaction_id,
                            amount=250.00,
                            payment_status='pending'
                        )
                        # Store in session
                        request.session['pending_payment_transaction_id'] = payment_transaction.id
                        request.session.save()
                except Exception as create_error:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Error creating payment transaction: {create_error}")
                    payment_transaction = None
            
            # Cache the transaction (or None) for 2 minutes
            cache.set(transaction_cache_key, payment_transaction, 120)
        
        # Check payment status
        if payment_transaction and payment_transaction.payment_status == 'pending':
            payment_pending = True
        
        # Always use 250.00 as the current price
        payment_amount = 250.00
        
    except Exception as e:
        import logging
        import traceback
        logger = logging.getLogger(__name__)
        logger.error(f"Error in payment_page view (outer try): {e}\n{traceback.format_exc()}")
        print(f"❌ Payment page error: {e}")
        # Continue with default values
    
    # Build context with safe defaults
    try:
        context = {
            'user_avatar': user_avatar or '',
            'username': username or 'User',
            'payment_transaction': payment_transaction,
            'payment_amount': payment_amount,
            'payment_done': payment_done,
            'payment_pending': payment_pending,
            'pending_transaction': payment_transaction if payment_pending else None,
        }
        
        # Check if mobile device
        is_mobile = is_mobile_device(request)
        template_name = 'payment-mobile.html' if is_mobile else 'payment.html'
        
        return render(request, template_name, context)
        
    except Exception as e:
        import logging
        import traceback
        logger = logging.getLogger(__name__)
        logger.error(f"Error rendering payment page: {e}\n{traceback.format_exc()}")
        print(f"❌ Payment page render error: {e}")
        
        # Return minimal safe context
        try:
            is_mobile = is_mobile_device(request)
            template_name = 'payment-mobile.html' if is_mobile else 'payment.html'
            return render(request, template_name, {
                'user_avatar': '',
                'username': 'User',
                'payment_transaction': None,
                'payment_amount': 250.00,
                'payment_done': False,
                'payment_pending': False,
                'pending_transaction': None,
            })
        except Exception as render_error:
            logger.error(f"Critical error rendering payment template: {render_error}")
            messages.error(request, "Unable to load payment page. Please try again later.")
            return redirect('/dashboard/')


def verify_payment(request):
    """Verify payment and update user payment status"""
    if request.method == 'POST':
        try:
            # Handle both JSON and form data
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                transaction_id = data.get('transaction_id')
                payment_proof = None
            else:
                transaction_id = request.POST.get('transaction_id')
                payment_proof = request.FILES.get('payment_proof') if request.FILES else None
            
            if not transaction_id:
                return JsonResponse({'success': False, 'message': 'Transaction ID is required'}, status=400)
            
            transaction = models.PaymentTransaction.objects.filter(transaction_id=transaction_id).first()
            
            if not transaction:
                return JsonResponse({'success': False, 'message': 'Transaction not found'}, status=404)
            
            # Update transaction with payment proof
            if payment_proof:
                transaction.payment_proof = payment_proof
                transaction.payment_status = 'pending'  # Admin needs to verify
                transaction.save()
                # Notify admin (mark as notified)
                if not transaction.admin_notified:
                    transaction.notify_admin()
            else:
                # If no proof uploaded, mark as pending for admin verification
                transaction.payment_status = 'pending'
                transaction.save()
                # Notify admin
                if not transaction.admin_notified:
                    transaction.notify_admin()
            
            # Send activity notification
            send_activity_notification(
                action_type='payment_submitted',
                user=transaction.user,
                details={
                    'transaction_id': transaction.transaction_id,
                    'amount': f'₹{transaction.amount}',
                    'payment_proof_uploaded': 'Yes' if payment_proof else 'No',
                    'status': transaction.payment_status,
                },
                request=request
            )
            
            # Clear session
            if 'pending_payment_user_id' in request.session:
                del request.session['pending_payment_user_id']
            if 'pending_payment_transaction_id' in request.session:
                del request.session['pending_payment_transaction_id']
            
            return JsonResponse({
                'success': True, 
                'message': 'Payment proof uploaded successfully. Your payment is under verification. You will get access once admin verifies your payment.',
                'status': 'pending'
            }, status=200)
                
        except Exception as e:
            print(f"Error verifying payment: {e}")
            import traceback
            traceback.print_exc()
            return JsonResponse({'success': False, 'message': str(e)}, status=500)


def submit_support_request(request):
    """Handle support request form submission"""
    if request.method == 'POST':
        try:
            form = SupportForm(request.POST, user=request.user if request.user.is_authenticated else None)
            if form.is_valid():
                support_request = form.save(commit=False)
                if request.user.is_authenticated:
                    support_request.user = request.user
                support_request.save()
                
                # Send email notification to all admin users
                try:
                    from django.core.mail import send_mail
                    from django.conf import settings
                    from django.contrib.auth import get_user_model
                    from django.contrib.sites.models import Site
                    
                    # Get all superuser/admin emails
                    User = get_user_model()
                    admin_users = User.objects.filter(is_superuser=True, is_active=True)
                    admin_emails = [user.email for user in admin_users if user.email]
                    
                    # If no admin emails found, use default
                    if not admin_emails:
                        admin_emails = [settings.DEFAULT_FROM_EMAIL] if settings.DEFAULT_FROM_EMAIL else ['admin@saryuparivar.com']
                    
                    # Get site domain for admin link
                    try:
                        current_site = Site.objects.get_current()
                        site_domain = current_site.domain
                    except Exception:
                        site_domain = request.get_host() if hasattr(request, 'get_host') else 'saryuparivar.com'
                    
                    admin_url = f"http{'s' if request.is_secure() else ''}://{site_domain}/admin/administration/supportrequest/{support_request.id}/change/"

                    subject = f"🔔 New Support Request: {support_request.subject}"
                    message_lines = [
                        "New support request received from Saryu Parivar website:",
                        "",
                        f"Name: {support_request.name}",
                        f"Email: {support_request.email}",
                        f"Phone: {support_request.phone_number or 'N/A'}",
                        "",
                        f"Subject: {support_request.subject}",
                        "Message:",
                        support_request.message,
                        "",
                        f"Priority: {support_request.get_priority_display()}",
                        f"Status: {support_request.get_status_display()}",
                        "",
                        f"Request ID: {support_request.id}",
                        f"View in admin: {admin_url}",
                    ]
                    message = "\n".join(message_lines)

                    if admin_emails:
                        send_mail(
                            subject=subject,
                            message=message,
                            from_email=settings.DEFAULT_FROM_EMAIL or None,
                            recipient_list=admin_emails,
                            fail_silently=True,
                        )
                except Exception as email_error:
                    # Don't break user flow if email fails; just log it
                    print(f"Error sending support request email notification: {email_error}")

                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': True,
                        'message': 'Thank you for contacting us! We will get back to you soon.'
                    })
                else:
                    messages.success(request, 'Thank you for contacting us! We will get back to you soon.')
                    return redirect(request.META.get('HTTP_REFERER', '/'))
            else:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'message': 'Please correct the errors in the form.',
                        'errors': form.errors
                    }, status=400)
                else:
                    messages.error(request, 'Please correct the errors in the form.')
                    return redirect(request.META.get('HTTP_REFERER', '/'))
        except Exception as e:
            print(f"Error submitting support request: {e}")
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'An error occurred. Please try again later.'
                }, status=500)
            else:
                messages.error(request, 'An error occurred. Please try again later.')
                return redirect(request.META.get('HTTP_REFERER', '/'))
    else:
        form = SupportForm(user=request.user if request.user.is_authenticated else None)
        return render(request, 'support_form.html', {'form': form})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'}, status=400)


def check_payment_status(request):
    """Check if user has completed payment"""
    if request.user.is_authenticated:
        return JsonResponse({
            'success': True,
            'payment_done': request.user.payment_done,
            'message': 'Payment completed' if request.user.payment_done else 'Payment pending'
        })
    return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
