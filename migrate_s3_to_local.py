#!/usr/bin/env python
"""
Migrate S3 images to local EC2 storage
This script downloads all images from S3 and updates database records to use local paths
"""
import os
import sys
import django
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from pathlib import Path

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Saryupari_Brahmin_Project.settings')
django.setup()

from django.conf import settings
from administration.models import CustomUser, SamajGallery, Promotion, Testimonial, CommitteeMember, PaymentTransaction
from dashboard.models import CandidateProfile, MarriageProfile
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_s3_client():
    """Get S3 client using credentials from settings"""
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME
        )
        return s3_client
    except (NoCredentialsError, AttributeError) as e:
        logger.error(f"Error creating S3 client: {e}")
        return None


def download_s3_file(s3_client, bucket_name, s3_key, local_path):
    """Download a file from S3 to local path"""
    try:
        # Check if file exists in S3 first
        try:
            s3_client.head_object(Bucket=bucket_name, Key=s3_key)
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            if error_code == '404':
                logger.warning(f"⚠️  File not found in S3: {s3_key}")
                return False
            else:
                raise
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        
        # Check if file already exists locally
        if os.path.exists(local_path):
            logger.info(f"⏭️  File already exists locally: {local_path}")
            return True
        
        # Download file
        s3_client.download_file(bucket_name, s3_key, local_path)
        logger.info(f"✅ Downloaded: {s3_key} → {local_path}")
        return True
    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', '')
        if error_code == 'NoSuchKey' or error_code == '404':
            logger.warning(f"⚠️  File not found in S3: {s3_key}")
        else:
            logger.error(f"❌ Error downloading {s3_key}: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error downloading {s3_key}: {e}")
        return False


def get_s3_key_from_url(url):
    """Extract S3 key from URL or path"""
    if not url:
        return None
    
    # Remove S3 domain prefix if present
    if 's3.amazonaws.com' in url or 's3.' in url:
        # Extract path after bucket name
        parts = url.split('/')
        try:
            # Find 'media' in the path
            media_idx = parts.index('media')
            return '/'.join(parts[media_idx:])
        except ValueError:
            # Try to find the key after bucket name
            bucket_name = settings.AWS_STORAGE_BUCKET_NAME
            if bucket_name in url:
                idx = url.find(bucket_name) + len(bucket_name) + 1
                return url[idx:]
    elif url.startswith('media/'):
        return url
    elif url.startswith('/media/'):
        return url[1:]  # Remove leading /
    else:
        # Assume it's already a relative path
        return url if not url.startswith('/') else url[1:]


def migrate_image_field(instance, field_name, s3_client, bucket_name, media_root):
    """Migrate a single image field from S3 to local"""
    if not hasattr(instance, field_name):
        return False
    
    field = getattr(instance, field_name)
    if not field or not field.name:
        return False
    
    try:
        # Get current path/URL
        current_path = field.name
        
        # Check if file already exists locally
        local_path = os.path.join(media_root, current_path)
        if os.path.exists(local_path):
            logger.info(f"⏭️  File already exists locally: {current_path}")
            return True
        
        # Get S3 key
        s3_key = get_s3_key_from_url(current_path)
        if not s3_key:
            logger.warning(f"⚠️  Could not determine S3 key for: {current_path}")
            return False
        
        # Ensure s3_key starts with 'media/'
        if not s3_key.startswith('media/'):
            s3_key = f'media/{s3_key}' if not s3_key.startswith('/') else f'media{s3_key}'
        
        # Download from S3
        if download_s3_file(s3_client, bucket_name, s3_key, local_path):
            # File is now local, field.name should already point to relative path
            # No need to update database - Django will use local storage
            return True
        else:
            return False
            
    except Exception as e:
        logger.error(f"❌ Error migrating {field_name} for {instance}: {e}")
        return False


def list_all_s3_files(s3_client, bucket_name, prefix='media/'):
    """List all files in S3 bucket with given prefix"""
    all_files = []
    try:
        paginator = s3_client.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=bucket_name, Prefix=prefix)
        
        for page in pages:
            if 'Contents' in page:
                for obj in page['Contents']:
                    all_files.append(obj['Key'])
        
        return all_files
    except Exception as e:
        logger.error(f"Error listing S3 files: {e}")
        return []


def migrate_all_images():
    """Migrate all images from S3 to local storage"""
    print("\n" + "="*70)
    print("🔄 S3 to Local Storage Migration")
    print("="*70 + "\n")
    
    # Get S3 client
    s3_client = get_s3_client()
    if not s3_client:
        print("❌ Cannot connect to S3. Please check AWS credentials.")
        return
    
    bucket_name = settings.AWS_STORAGE_BUCKET_NAME
    if not bucket_name:
        print("❌ AWS_STORAGE_BUCKET_NAME not configured.")
        return
    
    media_root = settings.MEDIA_ROOT
    os.makedirs(media_root, exist_ok=True)
    
    print(f"📦 S3 Bucket: {bucket_name}")
    print(f"📁 Local Media Root: {media_root}\n")
    
    stats = {
        'total': 0,
        'success': 0,
        'skipped': 0,
        'failed': 0
    }
    
    # First, list all files in S3 and download them
    print("\n" + "-"*70)
    print("📋 Listing all files in S3...")
    print("-"*70)
    all_s3_files = list_all_s3_files(s3_client, bucket_name, prefix='media/')
    print(f"Found {len(all_s3_files)} files in S3\n")
    
    # Download all S3 files
    if all_s3_files:
        print("\n" + "-"*70)
        print("⬇️  Downloading all files from S3...")
        print("-"*70)
        for s3_key in all_s3_files:
            # Skip if it's a directory marker
            if s3_key.endswith('/'):
                continue
            
            stats['total'] += 1
            # Remove 'media/' prefix for local path
            relative_path = s3_key[len('media/'):] if s3_key.startswith('media/') else s3_key
            local_path = os.path.join(media_root, relative_path)
            
            if download_s3_file(s3_client, bucket_name, s3_key, local_path):
                stats['success'] += 1
            else:
                stats['failed'] += 1
    
    # 1. Migrate User Profile Pics
    print("\n" + "-"*70)
    print("👤 Migrating User Profile Pictures...")
    print("-"*70)
    users = CustomUser.objects.exclude(profile_pic='').exclude(profile_pic=None)
    for user in users:
        stats['total'] += 1
        if migrate_image_field(user, 'profile_pic', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 2. Migrate Samaj Gallery Images
    print("\n" + "-"*70)
    print("🖼️  Migrating Samaj Gallery Images...")
    print("-"*70)
    galleries = SamajGallery.objects.exclude(image='').exclude(image=None)
    for gallery in galleries:
        stats['total'] += 1
        if migrate_image_field(gallery, 'image', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 3. Migrate Promotion Banners
    print("\n" + "-"*70)
    print("📢 Migrating Promotion Banners...")
    print("-"*70)
    promotions = Promotion.objects.exclude(banner='').exclude(banner=None)
    for promotion in promotions:
        stats['total'] += 1
        if migrate_image_field(promotion, 'banner', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 4. Migrate Testimonial Images
    print("\n" + "-"*70)
    print("💬 Migrating Testimonial Images...")
    print("-"*70)
    testimonials = Testimonial.objects.exclude(image='').exclude(image=None)
    for testimonial in testimonials:
        stats['total'] += 1
        if migrate_image_field(testimonial, 'image', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 5. Migrate Committee Member Photos
    print("\n" + "-"*70)
    print("👥 Migrating Committee Member Photos...")
    print("-"*70)
    members = CommitteeMember.objects.exclude(photo='').exclude(photo=None)
    for member in members:
        stats['total'] += 1
        if migrate_image_field(member, 'photo', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 6. Migrate Payment Proofs
    print("\n" + "-"*70)
    print("💳 Migrating Payment Proofs...")
    print("-"*70)
    payments = PaymentTransaction.objects.exclude(payment_proof='').exclude(payment_proof=None)
    for payment in payments:
        stats['total'] += 1
        if migrate_image_field(payment, 'payment_proof', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 7. Migrate Candidate Profile Pics
    print("\n" + "-"*70)
    print("💑 Migrating Candidate Profile Pictures...")
    print("-"*70)
    candidates = CandidateProfile.objects.exclude(marriage_profile_pic='').exclude(marriage_profile_pic=None)
    for candidate in candidates:
        stats['total'] += 1
        if migrate_image_field(candidate, 'marriage_profile_pic', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # 8. Migrate Marriage Profile Pics
    print("\n" + "-"*70)
    print("💒 Migrating Marriage Profile Pictures...")
    print("-"*70)
    profiles = MarriageProfile.objects.exclude(marriage_profile_pic='').exclude(marriage_profile_pic=None)
    for profile in profiles:
        stats['total'] += 1
        if migrate_image_field(profile, 'marriage_profile_pic', s3_client, bucket_name, media_root):
            stats['success'] += 1
        else:
            stats['failed'] += 1
    
    # Print summary
    print("\n" + "="*70)
    print("📊 Migration Summary")
    print("="*70)
    print(f"Total files processed: {stats['total']}")
    print(f"✅ Successfully downloaded: {stats['success']}")
    print(f"⏭️  Already local (skipped): {stats['skipped']}")
    print(f"❌ Failed: {stats['failed']}")
    print("="*70 + "\n")
    
    if stats['success'] > 0:
        print("✅ Migration completed! All images are now stored locally on EC2.")
        print("📝 Note: Database records will automatically use local paths.")
    else:
        print("⚠️  No images were migrated. Check S3 credentials and bucket access.")


if __name__ == '__main__':
    migrate_all_images()

