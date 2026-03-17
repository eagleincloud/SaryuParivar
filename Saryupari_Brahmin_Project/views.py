"""
Media file serving views - serves files from local EC2 storage
"""
from django.http import Http404, HttpResponse
from django.conf import settings
from django.views.static import serve
import os
import logging

logger = logging.getLogger(__name__)


def serve_media(request, file_path):
    """
    Serve media files from local EC2 storage
    
    URL pattern: /media/<file_path>
    Example: /media/user_profile_pics/image.jpg
    """
    try:
        # Serve from local media directory
        media_root = settings.MEDIA_ROOT
        full_path = os.path.join(media_root, file_path)
        
        # Security check: ensure the file is within MEDIA_ROOT
        full_path = os.path.normpath(full_path)
        if not full_path.startswith(os.path.normpath(str(media_root))):
            raise Http404("Invalid file path")
        
        # Check if file exists
        if not os.path.exists(full_path) or not os.path.isfile(full_path):
            raise Http404("File not found")
        
        # Use Django's static file serving
        return serve(request, file_path, document_root=media_root)
        
    except Http404:
        raise
    except Exception as e:
        logger.error(f"Error serving media file {file_path}: {e}")
        raise Http404("File not found")

