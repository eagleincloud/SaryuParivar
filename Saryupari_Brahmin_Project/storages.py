from storages.backends.s3boto3 import S3Boto3Storage
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from django.core.cache import cache
from botocore.exceptions import ClientError
import os
import logging

logger = logging.getLogger(__name__)

class MediaStorage(S3Boto3Storage):
    """
    Custom S3 storage for media files with fallback to local storage.
    All media files (images, uploads) are stored in S3 bucket: eicaws-saryupariwar
    
    This storage backend ensures all media files are fetched from and stored to S3.
    If S3 credentials are invalid, falls back to local storage.
    Images are accessible at: https://eicaws-saryupariwar.s3.amazonaws.com/media/[path]
    """
    location = 'media'
    file_overwrite = False
    bucket_name = settings.AWS_STORAGE_BUCKET_NAME
    region_name = settings.AWS_S3_REGION_NAME
    custom_domain = settings.AWS_S3_CUSTOM_DOMAIN
    # ACLs are disabled on this bucket - use bucket policy for public access instead
    default_acl = None  # Don't set ACLs (bucket doesn't support them)
    querystring_auth = False  # Don't add authentication to URLs
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialize fallback storage
        self._fallback_storage = None
        self._s3_available = self._check_s3_access()
    
    def _check_s3_access(self):
        """Check if S3 is accessible with current credentials - with caching"""
        cache_key = f's3_access_check_{self.bucket_name}'
        cached_result = cache.get(cache_key)
        if cached_result is not None:
            return cached_result
        
        try:
            # Try to access the bucket
            self.connection.meta.client.head_bucket(Bucket=self.bucket_name)
            result = True
        except (ClientError, Exception) as e:
            error_code = ''
            if hasattr(e, 'response'):
                error_code = e.response.get('Error', {}).get('Code', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch'):
                logger.warning(f"S3 access denied ({error_code}), falling back to local storage")
                result = False
            else:
                # For other errors, assume S3 is available but might have issues
                result = True
        
        # Cache the result for 10 minutes
        cache.set(cache_key, result, 600)
        return result
    
    def _get_fallback_storage(self):
        """Get local filesystem storage as fallback"""
        if self._fallback_storage is None:
            media_root = os.path.join(settings.BASE_DIR, 'media')
            os.makedirs(media_root, exist_ok=True)
            self._fallback_storage = FileSystemStorage(location=media_root)
        return self._fallback_storage
    
    def exists(self, name):
        """
        Override exists to handle permission errors gracefully.
        If we can't check existence (403 error), check local storage and allow upload.
        """
        if not self._s3_available:
            return self._get_fallback_storage().exists(name)
        
        try:
            return super().exists(name)
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch', 'AccessDenied'):
                # Permission error - check local storage
                print(f"⚠️  S3 exists check failed ({error_code}) for {name}, checking local storage")
                self._s3_available = False  # Mark S3 as unavailable
                return self._get_fallback_storage().exists(name)
            # For other errors, assume file doesn't exist (allows upload)
            print(f"⚠️  S3 exists check error ({error_code}) for {name}, assuming doesn't exist")
            return False
        except Exception as e:
            # Any other error - check local storage
            print(f"⚠️  Unexpected error checking S3 file existence {name}: {e}, checking local")
            try:
                return self._get_fallback_storage().exists(name)
            except:
                return False
    
    def _save(self, name, content):
        """
        Override _save to ensure no ACL is passed (bucket doesn't support ACLs).
        Handles permission errors gracefully.
        """
        # Temporarily set default_acl to None to prevent ACL from being passed
        original_acl = self.default_acl
        self.default_acl = None
        
        try:
            # Call parent _save without ACL
            return super()._save(name, content)
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch', 'AccessDenied', 'AccessControlListNotSupported'):
                # Permission error - raise to be caught by save() method
                raise
            # For other errors, restore ACL and re-raise
            self.default_acl = original_acl
            raise
        finally:
            # Restore original ACL setting
            self.default_acl = original_acl
    
    def save(self, name, content, max_length=None):
        """
        Save file to S3, or fallback to local storage if S3 is not available.
        Handles all permission errors gracefully.
        """
        if not self._s3_available:
            # Use local storage
            return self._get_fallback_storage().save(name, content, max_length)
        
        try:
            # Save without ACLs (bucket doesn't support them)
            return super().save(name, content, max_length)
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            error_message = e.response.get('Error', {}).get('Message', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch', 'AccessDenied', 'AccessControlListNotSupported'):
                # Permission error - fall back to local storage
                print(f"⚠️  S3 upload failed ({error_code}: {error_message}), saving to local storage")
                self._s3_available = False  # Mark S3 as unavailable
                return self._get_fallback_storage().save(name, content, max_length)
            # For other errors, log and try local storage as fallback
            print(f"⚠️  S3 upload error ({error_code}: {error_message}), falling back to local storage")
            try:
                return self._get_fallback_storage().save(name, content, max_length)
            except Exception as fallback_error:
                print(f"❌ Local storage fallback also failed: {fallback_error}")
                raise
        except Exception as e:
            # Any other error - try local storage
            print(f"⚠️  Unexpected error during S3 save: {e}, trying local storage")
            try:
                return self._get_fallback_storage().save(name, content, max_length)
            except:
                raise
    
    def open(self, name, mode='rb'):
        """Open file from S3, or fallback to local storage"""
        if not self._s3_available:
            return self._get_fallback_storage().open(name, mode)
        
        try:
            return super().open(name, mode)
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch', 'NoSuchKey', 'AccessDenied'):
                # Permission or not found error - fall back to local storage
                print(f"⚠️  S3 file access failed ({error_code}) for {name}, trying local storage")
                try:
                    return self._get_fallback_storage().open(name, mode)
                except FileNotFoundError:
                    # File doesn't exist locally either
                    raise FileNotFoundError(f"File not found: {name}")
            # For other errors, try local storage as fallback
            print(f"⚠️  S3 open error ({error_code}) for {name}, trying local storage")
            try:
                return self._get_fallback_storage().open(name, mode)
            except:
                raise
        except Exception as e:
            # Any other error - try local storage
            print(f"⚠️  Unexpected error opening S3 file {name}: {e}, trying local storage")
            try:
                return self._get_fallback_storage().open(name, mode)
            except:
                raise
    
    def url(self, name):
        """Get URL for file - try S3 first, then local"""
        if not self._s3_available:
            return self._get_fallback_storage().url(name)
        
        try:
            # Try to get S3 URL
            s3_url = super().url(name)
            return s3_url
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', '')
            if error_code in ('403', 'Forbidden', 'InvalidAccessKeyId', 'SignatureDoesNotMatch', 'AccessDenied'):
                # Permission error - fall back to local
                print(f"⚠️  S3 URL access denied ({error_code}) for {name}, using local URL")
                self._s3_available = False
                return self._get_fallback_storage().url(name)
            # For other errors, try to return S3 URL anyway (might work)
            try:
                return super().url(name)
            except:
                return self._get_fallback_storage().url(name)
        except Exception as e:
            # Any other error - fall back to local URL
            print(f"⚠️  Error getting S3 URL for {name}: {e}, using local URL")
            try:
                return self._get_fallback_storage().url(name)
            except:
                # Last resort - return empty string or placeholder
                return f'/media/{name}' if name else ''


def safe_get_image_url(image_field, default=''):
    """
    Safely get URL from an ImageField or FileField.
    Handles S3 permission errors and missing files gracefully.
    Uses caching to reduce S3 calls.
    
    Args:
        image_field: Django ImageField or FileField instance
        default: Default value to return if URL cannot be retrieved
    
    Returns:
        str: Image URL or default value
    """
    if not image_field:
        return default
    
    # Create cache key from field name
    cache_key = None
    if hasattr(image_field, 'name') and image_field.name:
        cache_key = f'image_url_{image_field.name}'
        cached_url = cache.get(cache_key)
        if cached_url is not None:
            return cached_url
    
    try:
        url = default
        if hasattr(image_field, 'url'):
            url = image_field.url
        elif hasattr(image_field, 'name') and image_field.name:
            # Field has a name but no URL method - construct URL
            storage = getattr(image_field, 'storage', None)
            if storage:
                try:
                    url = storage.url(image_field.name)
                except Exception as e:
                    logger.warning(f"Error getting URL from storage for {image_field.name}: {e}")
                    url = f'/media/{image_field.name}' if image_field.name else default
            else:
                url = f'/media/{image_field.name}' if image_field.name else default
        
        # Cache successful URL for 5 minutes
        if cache_key and url != default:
            cache.set(cache_key, url, 300)
        
        return url
    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', '')
        logger.warning(f"S3 permission error getting image URL ({error_code}): {e}")
        # Try to construct a fallback URL
        if hasattr(image_field, 'name') and image_field.name:
            fallback_url = f'/media/{image_field.name}'
            if cache_key:
                cache.set(cache_key, fallback_url, 300)  # Cache fallback too
            return fallback_url
        return default
    except Exception as e:
        logger.warning(f"Error getting image URL: {e}")
        # Try to construct a fallback URL
        if hasattr(image_field, 'name') and image_field.name:
            fallback_url = f'/media/{image_field.name}'
            if cache_key:
                cache.set(cache_key, fallback_url, 300)  # Cache fallback too
            return fallback_url
        return default
