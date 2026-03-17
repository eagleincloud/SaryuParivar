#!/usr/bin/env python
"""
Populate database with images from local media folder
This script scans the local media directory and creates database entries
"""
import os
import sys
import django

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Saryupari_Brahmin_Project.settings')
django.setup()

from administration.models import SamajGallery, Promotion, Testimonial
from django.conf import settings

def populate_gallery_images():
    """Create SamajGallery entries from local media/samaj_gallery folder"""
    print("\n📸 Populating Gallery Images...")
    print("=" * 60)
    
    gallery_dir = os.path.join(settings.MEDIA_ROOT, 'samaj_gallery')
    if not os.path.exists(gallery_dir):
        print(f"  ⚠️  Gallery directory not found: {gallery_dir}")
        return 0
    
    image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp')
    created = 0
    updated = 0
    
    for filename in os.listdir(gallery_dir):
        if not filename.lower().endswith(image_extensions):
            continue
        
        # Create relative path (without media/ prefix, storage adds it)
        relative_path = f'samaj_gallery/{filename}'
        
        # Extract title from filename
        title = filename.replace('_', ' ').replace('-', ' ').replace('.jpg', '').replace('.jpeg', '').replace('.png', '').replace('.gif', '').replace('.webp', '').replace('.bmp', '').title()
        title = ' '.join(title.split())
        if not title:
            title = "Gallery Image"
        
        # Check if already exists
        existing = SamajGallery.objects.filter(image=relative_path).first()
        
        if existing:
            print(f"  ✓ Already exists: {title}")
            updated += 1
        else:
            gallery = SamajGallery.objects.create(title=title)
            gallery.image.name = relative_path
            gallery.save()
            created += 1
            print(f"  ✓ Created: {title} -> {relative_path}")
    
    print(f"\n  Summary: Created {created}, Updated {updated}")
    return created

def populate_promotions():
    """Create Promotion entries from local media/promotions folder"""
    print("\n🎯 Populating Promotions...")
    print("=" * 60)
    
    promotions_dir = os.path.join(settings.MEDIA_ROOT, 'promotions')
    if not os.path.exists(promotions_dir):
        print(f"  ⚠️  Promotions directory not found: {promotions_dir}")
        return 0
    
    image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp')
    created = 0
    updated = 0
    
    for filename in os.listdir(promotions_dir):
        if not filename.lower().endswith(image_extensions):
            continue
        
        relative_path = f'promotions/{filename}'
        
        # Extract title from filename
        title = filename.replace('_', ' ').replace('-', ' ').replace('.jpg', '').replace('.jpeg', '').replace('.png', '').replace('.gif', '').replace('.webp', '').replace('.bmp', '').title()
        title = ' '.join(title.split())
        if not title:
            title = "Promotion"
        
        existing = Promotion.objects.filter(banner=relative_path).first()
        
        if existing:
            print(f"  ✓ Already exists: {title}")
            updated += 1
        else:
            promotion = Promotion.objects.create()
            promotion.banner.name = relative_path
            promotion.save()
            created += 1
            print(f"  ✓ Created: {title} -> {relative_path}")
    
    print(f"\n  Summary: Created {created}, Updated {updated}")
    return created

def populate_testimonials():
    """Create Testimonial entries from local media/testimony_images folder"""
    print("\n💬 Populating Testimonials...")
    print("=" * 60)
    
    testimonials_dir = os.path.join(settings.MEDIA_ROOT, 'testimony_images')
    if not os.path.exists(testimonials_dir):
        print(f"  ⚠️  Testimonials directory not found: {testimonials_dir}")
        return 0
    
    image_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp')
    created = 0
    updated = 0
    
    for filename in os.listdir(testimonials_dir):
        if not filename.lower().endswith(image_extensions):
            continue
        
        relative_path = f'testimony_images/{filename}'
        
        # Extract name from filename
        name = filename.replace('_', ' ').replace('-', ' ').replace('.jpg', '').replace('.jpeg', '').replace('.png', '').replace('.gif', '').replace('.webp', '').replace('.bmp', '').title()
        name = ' '.join(name.split())
        if not name:
            name = "Testimonial"
        
        existing = Testimonial.objects.filter(image=relative_path).first()
        
        if existing:
            print(f"  ✓ Already exists: {name}")
            updated += 1
        else:
            testimonial = Testimonial.objects.create()
            testimonial.image.name = relative_path
            testimonial.save()
            created += 1
            print(f"  ✓ Created: {name} -> {relative_path}")
    
    print(f"\n  Summary: Created {created}, Updated {updated}")
    return created

if __name__ == '__main__':
    print("=" * 60)
    print("Populating Database from Local Media Files")
    print("=" * 60)
    
    total_created = 0
    total_created += populate_gallery_images()
    total_created += populate_promotions()
    total_created += populate_testimonials()
    
    print("\n" + "=" * 60)
    print(f"✅ Complete! Created {total_created} total entries")
    print("=" * 60)
