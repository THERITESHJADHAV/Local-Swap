"""
Seed script to populate MongoDB with demo data matching the UI screenshots.
Run: python seed_data.py
"""
import os
import sys
import io
from datetime import datetime, timedelta

# Fix Windows console encoding for emoji output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localswap.settings')

# Add parent dir to path so Django can find the project
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import django
django.setup()

from localswap.db import get_db


def seed():
    """Seed all collections with demo data."""
    db = get_db()

    # Clear existing data
    for col in ['users', 'categories', 'exchanges', 'conversations', 'messages', 'skillloops', 'loop_stats',
                'community_posts', 'community_events', 'community_contributors']:
        db[col].drop()

    print("🗑️  Cleared existing data")

    # ===========================
    # CATEGORIES
    # ===========================
    categories = [
        {'_id': 'cat_home', 'name': 'Home & Repair work', 'image_url': '/categories/home.png', 'icon': '🔧'},
        {'_id': 'cat_education', 'name': 'Education & Tutoring', 'image_url': '/categories/education.png', 'icon': '📚'},
        {'_id': 'cat_creative', 'name': 'Creative & Design', 'image_url': '/categories/creative.png', 'icon': '🎨'},
        {'_id': 'cat_tech', 'name': 'Tech & Digital Help', 'image_url': '/categories/tech.png', 'icon': '💻'},
        {'_id': 'cat_health', 'name': 'Health & Wellness', 'image_url': '/categories/health.png', 'icon': '🧘'},
        {'_id': 'cat_craft', 'name': 'Handmade & Craft Skills', 'image_url': '/categories/craft.png', 'icon': '✂️'},
        {'_id': 'cat_language', 'name': 'Language & Cultural Exchange', 'image_url': '/categories/language.png', 'icon': '🌍'},
    ]
    db['categories'].insert_many(categories)
    print(f"✅ Inserted {len(categories)} categories")

    # ===========================
    # USERS
    # ===========================
    users = [
        # Current user (Maria Garcia)
        {
            '_id': 'user_maria',
            'display_name': 'Maria Garcia',
            'email': 'maria@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Maria',
            'level': 'Level 3 Barterer',
            'rating': 4.7,
            'total_swaps': 28,
            'is_verified': True,
            'is_current_user': True,
            'distance': 0,
            'skills_offering': ['Web Design', 'Gardening'],
            'skills_seeking': ['Piano Lessons', 'Photography'],
            'bio': 'Creative designer who loves gardening. Looking to learn piano and photography!',
            'location': {'lat': 40.7128, 'lng': -74.0060},
            'category_ids': ['cat_creative', 'cat_home'],
        },
        # James Miller
        {
            '_id': 'user_james',
            'display_name': 'James Miller',
            'email': 'james@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=James',
            'level': 'Level 4 Barterer',
            'rating': 4.8,
            'total_swaps': 24,
            'is_verified': True,
            'is_current_user': False,
            'distance': 0.5,
            'skills_offering': ['Carpentry'],
            'skills_seeking': ['Gardening Help'],
            'bio': 'I can fix your cabinets or build shelves. Looking for someone to help prep my garden beds for spring.',
            'location': {'lat': 40.7148, 'lng': -74.0080},
            'category_ids': ['cat_home'],
        },
        # Priya Patel
        {
            '_id': 'user_priya',
            'display_name': 'Priya Patel',
            'email': 'priya@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Priya',
            'level': 'Level 5 Barterer',
            'rating': 5.0,
            'total_swaps': 12,
            'is_verified': False,
            'is_current_user': False,
            'distance': 1.2,
            'skills_offering': ['Plumbing'],
            'skills_seeking': ['Bike Repair'],
            'bio': 'Certified math teacher. My bike chain broke and I need a tune-up. Happy to teach your kids algebra!',
            'location': {'lat': 40.7180, 'lng': -74.0100},
            'category_ids': ['cat_home', 'cat_education'],
        },
        # Robert Johnson
        {
            '_id': 'user_robert',
            'display_name': 'Robert Johnson',
            'email': 'robert@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Robert',
            'level': 'Level 4 Barterer',
            'rating': 4.8,
            'total_swaps': 45,
            'is_verified': True,
            'is_current_user': False,
            'distance': 2.0,
            'skills_offering': ['Electrical Repairs'],
            'skills_seeking': ['Piano Lessons'],
            'bio': "Professional chef offering weekly meal prep. Always wanted to learn jazz piano. Let's trade!",
            'location': {'lat': 40.7200, 'lng': -74.0120},
            'category_ids': ['cat_home'],
        },
        # Sarah Lee
        {
            '_id': 'user_sarah',
            'display_name': 'Sarah Lee',
            'email': 'sarah@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Sarah',
            'level': 'Level 1 Barterer',
            'rating': 0,
            'total_swaps': 0,
            'is_verified': False,
            'is_current_user': False,
            'distance': 0.8,
            'skills_offering': ['Painting'],
            'skills_seeking': [],
            'bio': 'New to bartering! I love painting and am looking for opportunities to trade my skills.',
            'location': {'lat': 40.7160, 'lng': -74.0070},
            'category_ids': ['cat_creative'],
        },
        # Amir Hassan
        {
            '_id': 'user_amir',
            'display_name': 'Amir Hassan',
            'email': 'amir@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Amir',
            'level': 'Level 3 Barterer',
            'rating': 4.5,
            'total_swaps': 18,
            'is_verified': False,
            'is_current_user': False,
            'distance': 3.5,
            'skills_offering': ['Bicycle Repair'],
            'skills_seeking': [],
            'bio': 'Bicycle repair expert. Can fix any bike issue from flat tires to gear problems.',
            'location': {'lat': 40.7250, 'lng': -74.0150},
            'category_ids': ['cat_home'],
        },
        # Marcus Johnson (for Skill Loops)
        {
            '_id': 'user_marcus',
            'display_name': 'Marcus Johnson',
            'email': 'marcus@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Marcus',
            'level': 'Level 3 Barterer',
            'rating': 4.6,
            'total_swaps': 15,
            'is_verified': True,
            'is_current_user': False,
            'distance': 1.5,
            'skills_offering': ['Guitar Lesson'],
            'skills_seeking': ['English Lesson'],
            'bio': 'Music teacher offering guitar lessons.',
            'location': {'lat': 40.7170, 'lng': -74.0090},
            'category_ids': ['cat_education'],
        },
        # Sarah Chen (for Skill Loops)
        {
            '_id': 'user_sarah_chen',
            'display_name': 'Sarah Chen',
            'email': 'sarahchen@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=SarahChen',
            'level': 'Level 2 Barterer',
            'rating': 4.4,
            'total_swaps': 8,
            'is_verified': False,
            'is_current_user': False,
            'distance': 2.5,
            'skills_offering': ['Python Coding'],
            'skills_seeking': ['Guitar Lesson'],
            'bio': 'Software developer offering Python lessons.',
            'location': {'lat': 40.7220, 'lng': -74.0130},
            'category_ids': ['cat_tech'],
        },
        # Li Wei (for Skill Loops)
        {
            '_id': 'user_li',
            'display_name': 'Li Wei',
            'email': 'li@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=LiWei',
            'level': 'Level 2 Barterer',
            'rating': 4.3,
            'total_swaps': 6,
            'is_verified': False,
            'is_current_user': False,
            'distance': 3.0,
            'skills_offering': ['Gardening'],
            'skills_seeking': ['Web Design'],
            'bio': 'Gardening enthusiast looking for web design help.',
            'location': {'lat': 40.7240, 'lng': -74.0140},
            'category_ids': ['cat_home'],
        },
        # Elena Rossi (for Exchanges)
        {
            '_id': 'user_elena',
            'display_name': 'Elena Rossi',
            'email': 'elena@example.com',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Elena',
            'level': 'Level 2 Barterer',
            'rating': 4.2,
            'total_swaps': 5,
            'is_verified': False,
            'is_current_user': False,
            'distance': 4.0,
            'skills_offering': ['Spanish Lessons'],
            'skills_seeking': ['English Lessons'],
            'bio': 'Language exchange: Spanish for English.',
            'location': {'lat': 40.7260, 'lng': -74.0160},
            'category_ids': ['cat_language'],
        },
    ]
    db['users'].insert_many(users)
    print(f"✅ Inserted {len(users)} users")

    # ===========================
    # EXCHANGES
    # ===========================
    exchanges = [
        # James Miller - Cabinet Carpentry ⇄ Gardening (In Progress)
        {
            '_id': 'ex_james',
            'status': 'in_progress',
            'status_display': 'In Progress',
            'status_class': 'scheduling',
            'status_label': 'Scheduling details',
            'offering_user': 'user_james',
            'offering_user_name': 'James',
            'offering_skill': 'Cabinet Carpentry',
            'offering_detail': 'cabinet repair',
            'receiving_user': 'user_maria',
            'receiving_skill': 'Gardening',
            'exchange_count': 3,
            'estimated_value': '2 hours',
            'skill_level': 'Intermediate',
            'conversation_id': 'conv_james',
            'time_display': '2h',
            'other_user': {
                'display_name': 'James Miller',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=James',
            },
            'appointments': [
                {
                    'date': 'Thu, Oct 27 · 2:00 PM ~ 4:00 PM',
                    'time': '2:00 PM - 4:00 PM',
                    'type': 'Video Call scheduled',
                    'description': 'On-site garden prep + cabinet inspection',
                },
            ],
            'shared_files': [
                {'name': 'garden_layout.pdf', 'type': 'pdf'},
                {'name': 'cabinet_dimensions.jpg', 'type': 'jpg'},
            ],
        },
        # Priya Patel - Math tutoring ⇄ Web design help (Scheduled)
        {
            '_id': 'ex_priya',
            'status': 'scheduled',
            'status_display': 'Scheduled',
            'status_class': 'awaiting',
            'status_label': 'Awaiting confirmation',
            'offering_user': 'user_priya',
            'offering_user_name': 'Priya',
            'offering_skill': 'Math tutoring',
            'offering_detail': 'algebra tutoring',
            'receiving_user': 'user_maria',
            'receiving_skill': 'Web design help',
            'exchange_count': 2,
            'estimated_value': '3 hours',
            'skill_level': 'Beginner',
            'conversation_id': 'conv_priya',
            'time_display': '1d',
            'other_user': {
                'display_name': 'Priya Patel',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Priya',
            },
            'appointments': [],
            'shared_files': [],
        },
        # Robert Johnson - Meal prep coaching ⇄ Guitar lessons (Completed)
        {
            '_id': 'ex_robert',
            'status': 'completed',
            'status_display': 'Completed',
            'status_class': 'completed',
            'status_label': 'Completed',
            'offering_user': 'user_robert',
            'offering_user_name': 'Robert',
            'offering_skill': 'Meal prep coaching',
            'offering_detail': 'weekly meal prep',
            'receiving_user': 'user_maria',
            'receiving_skill': 'Guitar lessons',
            'exchange_count': 4,
            'estimated_value': '4 hours',
            'skill_level': 'Advanced',
            'conversation_id': 'conv_robert',
            'time_display': '3d',
            'other_user': {
                'display_name': 'Robert Johnson',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Robert',
            },
            'appointments': [],
            'shared_files': [],
        },
        # Elena Rossi - Language exchange (Scheduled)
        {
            '_id': 'ex_elena',
            'status': 'scheduled',
            'status_display': 'Scheduled',
            'status_class': 'next-session',
            'status_label': 'Next session Tue - 6 PM',
            'offering_user': 'user_elena',
            'offering_user_name': 'Elena',
            'offering_skill': 'Language exchange: Spanish',
            'offering_detail': 'Spanish conversation practice',
            'receiving_user': 'user_maria',
            'receiving_skill': 'English',
            'exchange_count': 2,
            'estimated_value': '1.5 hours',
            'skill_level': 'Intermediate',
            'conversation_id': 'conv_elena',
            'time_display': '1w',
            'other_user': {
                'display_name': 'Elena Rossi',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Elena',
            },
            'appointments': [],
            'shared_files': [],
        },
    ]
    db['exchanges'].insert_many(exchanges)
    print(f"✅ Inserted {len(exchanges)} exchanges")

    # ===========================
    # CONVERSATIONS
    # ===========================
    conversations = [
        {
            '_id': 'conv_james',
            'other_user': {
                'display_name': 'James Miller',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=James',
            },
            'exchange_summary': 'Trading Carpentry for Gardening',
            'last_message': 'That time works perfectly for ...',
            'last_message_time': datetime(2024, 10, 24, 10, 38).isoformat(),
            'last_message_time_display': '2m',
            'unread_count': 1,
            'exchange': {
                'offering_user_name': 'James',
                'offering_skill': 'Carpentry',
                'receiving_skill': 'Gardening',
                'estimated_value': '2 Hours',
                'appointments': [
                    {
                        'date': 'Thu, Oct 27',
                        'time': '2:00 PM - 4:00 PM',
                        'type': 'Video Call scheduled',
                    },
                ],
                'shared_files': [
                    {'name': 'garden_layout.pdf', 'type': 'pdf'},
                    {'name': 'cabinet_dims.jpg', 'type': 'img'},
                ],
            },
        },
        {
            '_id': 'conv_priya',
            'other_user': {
                'display_name': 'Priya Patel',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Priya',
            },
            'exchange_summary': 'Trading Math Tutoring for Web Design',
            'last_message': 'Did you see the math problem I se...',
            'last_message_time': datetime(2024, 10, 24, 9, 0).isoformat(),
            'last_message_time_display': '2h',
            'unread_count': 0,
            'exchange': {
                'offering_user_name': 'Priya',
                'offering_skill': 'Math Tutoring',
                'receiving_skill': 'Web Design',
                'estimated_value': '3 Hours',
                'appointments': [],
                'shared_files': [],
            },
        },
        {
            '_id': 'conv_robert',
            'other_user': {
                'display_name': 'Robert Johnson',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Robert',
            },
            'exchange_summary': 'Trading Meal Prep for Guitar Lessons',
            'last_message': 'The meal prep containers are ready.',
            'last_message_time': datetime(2024, 10, 23, 14, 0).isoformat(),
            'last_message_time_display': '1d',
            'unread_count': 0,
            'exchange': {
                'offering_user_name': 'Robert',
                'offering_skill': 'Meal Prep',
                'receiving_skill': 'Guitar Lessons',
                'estimated_value': '4 Hours',
                'appointments': [],
                'shared_files': [],
            },
        },
    ]
    db['conversations'].insert_many(conversations)
    print(f"✅ Inserted {len(conversations)} conversations")

    # ===========================
    # MESSAGES (James Miller conversation)
    # ===========================
    base_time = datetime(2024, 10, 24, 10, 0)
    messages = [
        {
            '_id': 'msg_1',
            'conversation_id': 'conv_james',
            'sender_id': 'user_james',
            'content': "Hi Maria! I've been looking at my schedule for next week.",
            'timestamp': (base_time + timedelta(minutes=30)).isoformat(),
            'is_mine': False,
            'is_read': True,
        },
        {
            '_id': 'msg_2',
            'conversation_id': 'conv_james',
            'sender_id': 'user_maria',
            'content': 'Hey James! Great. I have Tuesday and Thursday afternoons free for the garden work.',
            'timestamp': (base_time + timedelta(minutes=32)).isoformat(),
            'is_mine': True,
            'is_read': True,
        },
        {
            '_id': 'msg_3',
            'conversation_id': 'conv_james',
            'sender_id': 'user_james',
            'content': "Thursday works best for me. Shall we say 2 PM? I can bring my tools for the cabinet fix afterwards.",
            'timestamp': (base_time + timedelta(minutes=33)).isoformat(),
            'is_mine': False,
            'is_read': True,
        },
        {
            '_id': 'msg_4',
            'conversation_id': 'conv_james',
            'sender_id': 'user_maria',
            'content': 'Thursday at 2 PM sounds perfect. Do you want to do a quick video call beforehand to discuss the materials needed?',
            'timestamp': (base_time + timedelta(minutes=35)).isoformat(),
            'is_mine': True,
            'is_read': True,
        },
        {
            '_id': 'msg_5',
            'conversation_id': 'conv_james',
            'sender_id': 'user_james',
            'content': "That time works perfectly for me! Let's hop on a call now if you're free?",
            'timestamp': (base_time + timedelta(minutes=38)).isoformat(),
            'is_mine': False,
            'is_read': False,
        },
        # Additional message from screenshot 3
        {
            '_id': 'msg_6',
            'conversation_id': 'conv_james',
            'sender_id': 'user_james',
            'content': "Amazing. Could we do a quick video call beforehand to walk through the materials you already have for the raised beds?",
            'timestamp': (base_time + timedelta(minutes=41)).isoformat(),
            'is_mine': False,
            'is_read': True,
        },
    ]
    db['messages'].insert_many(messages)
    print(f"✅ Inserted {len(messages)} messages")

    # ===========================
    # SKILL LOOPS
    # ===========================
    skill_loops = [
        # Loop 1: English • Music • Coding Loop (Perfect Match)
        {
            '_id': 'loop_1',
            'title': 'English • Music • Coding Loop',
            'status': 'perfect',
            'waiting_text': 'Waiting for confirmation',
            'needs_more': False,
            'participants': [
                {
                    'user_id': 'user_maria',
                    'display_name': 'Maria Garcia',
                    'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Maria',
                    'offers': 'English Lesson',
                    'receives': 'Coding Help',
                    'is_you': True,
                    'is_ready': False,
                    'is_placeholder': False,
                },
                {
                    'user_id': 'user_marcus',
                    'display_name': 'Marcus Johnson',
                    'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Marcus',
                    'offers': 'Guitar Lesson',
                    'receives': 'English Lesson',
                    'is_you': False,
                    'is_ready': False,
                    'is_placeholder': False,
                },
                {
                    'user_id': 'user_sarah_chen',
                    'display_name': 'Sarah Chen',
                    'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=SarahChen',
                    'offers': 'Python Coding',
                    'receives': 'Guitar Lesson',
                    'is_you': False,
                    'is_ready': False,
                    'is_placeholder': False,
                },
                {
                    'display_name': 'Maria',
                    'is_placeholder': True,
                    'is_you': False,
                    'is_ready': False,
                },
            ],
        },
        # Loop 2: Web Design • Gardening • Photography (Potential)
        {
            '_id': 'loop_2',
            'title': 'Web Design • Gardening • Photography',
            'status': 'potential',
            'waiting_text': 'Needs one more person',
            'needs_more': True,
            'participants': [
                {
                    'user_id': 'user_maria',
                    'display_name': 'Maria Garcia',
                    'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Maria',
                    'offers': 'Web Design',
                    'receives': 'Photography',
                    'is_you': True,
                    'is_ready': False,
                    'is_placeholder': False,
                },
                {
                    'user_id': 'user_li',
                    'display_name': 'Li Wei',
                    'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=LiWei',
                    'offers': 'Gardening',
                    'receives': 'Web Design',
                    'is_you': False,
                    'is_ready': True,
                    'is_placeholder': False,
                },
                {
                    'display_name': 'Anyone',
                    'is_placeholder': True,
                    'is_you': False,
                    'is_ready': False,
                    'offers': 'Photography',
                    'receives': '',
                },
                {
                    'display_name': 'Maria',
                    'is_placeholder': True,
                    'is_you': False,
                    'is_ready': False,
                },
            ],
        },
    ]
    db['skillloops'].insert_many(skill_loops)
    print(f"✅ Inserted {len(skill_loops)} skill loops")

    # ===========================
    # LOOP STATS
    # ===========================
    loop_stats = {
        '_id': 'stats_maria',
        'user_id': 'current_user',
        'loops_completed': 4,
        'hours_exchanged': 12.5,
        'people_helped': 7,
    }
    db['loop_stats'].insert_one(loop_stats)
    print("✅ Inserted loop stats")

    # ===========================
    # COMMUNITY POSTS
    # ===========================
    # Copy seed image into media directory so it's served by Django
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    media_community_dir = os.path.join(backend_dir, 'media', 'community')
    os.makedirs(media_community_dir, exist_ok=True)

    seed_image_src = os.path.join(backend_dir, 'seed_images', 'garden_showcase.png')
    seed_image_dst = os.path.join(media_community_dir, 'garden_showcase.png')
    if os.path.exists(seed_image_src):
        import shutil
        shutil.copy2(seed_image_src, seed_image_dst)
        print("✅ Copied seed image to media/community/")
    else:
        print("⚠️  Seed image not found at seed_images/garden_showcase.png — post will have no image")

    community_posts = [
        {
            '_id': 'post_1',
            'author': {
                'display_name': 'Marcus Johnson',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=Marcus',
            },
            'post_type': 'discussion',
            'content': "Anyone have experience fixing vintage bicycles? I have a 1980s Schwinn that needs some derailleur work. I'm offering guitar lessons in exchange, but I'd also just love some advice on where to source parts locally!",
            'image_url': '',
            'likes_count': 12,
            'comments_count': 4,
            'time_display': '2 hours ago',
            'created_at': (base_time - timedelta(hours=2)).isoformat(),
        },
        {
            '_id': 'post_2',
            'author': {
                'display_name': 'Li Wei',
                'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=LiWei',
            },
            'post_type': 'showcase',
            'content': 'Huge thanks to Sarah for the gardening help! We transformed my backyard over the weekend. Check out the before and after. This community rocks! 🌿 ✨',
            'image_url': '/media/community/garden_showcase.png',
            'likes_count': 24,
            'comments_count': 8,
            'time_display': '5 hours ago',
            'created_at': (base_time - timedelta(hours=5)).isoformat(),
        },
    ]
    db['community_posts'].insert_many(community_posts)
    print(f"✅ Inserted {len(community_posts)} community posts")

    # ===========================
    # COMMUNITY EVENTS
    # ===========================
    community_events = [
        {
            '_id': 'event_1',
            'name': 'Repair Café',
            'day': '24',
            'month': 'OCT',
            'time': '10:00 AM',
            'location': 'Main Hall',
            'event_date': '2024-10-24',
        },
        {
            '_id': 'event_2',
            'name': 'Skill Swap Meetup',
            'day': '02',
            'month': 'NOV',
            'time': '6:00 PM',
            'location': 'Public Library',
            'event_date': '2024-11-02',
        },
        {
            '_id': 'event_3',
            'name': 'Pottery Workshop',
            'day': '15',
            'month': 'NOV',
            'time': '2:00 PM',
            'location': 'Art Studio',
            'event_date': '2024-11-15',
        },
    ]
    db['community_events'].insert_many(community_events)
    print(f"✅ Inserted {len(community_events)} community events")

    # ===========================
    # TOP CONTRIBUTORS
    # ===========================
    community_contributors = [
        {
            '_id': 'contrib_1',
            'rank': 1,
            'display_name': 'Sarah Jenkins',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=SarahJenkins',
        },
        {
            '_id': 'contrib_2',
            'rank': 2,
            'display_name': 'Carlos Ruiz',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=CarlosRuiz',
        },
        {
            '_id': 'contrib_3',
            'rank': 3,
            'display_name': 'Aisha Khan',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=AishaKhan',
        },
        {
            '_id': 'contrib_4',
            'rank': 4,
            'display_name': 'Tom Baker',
            'avatar_url': 'https://api.dicebear.com/7.x/avataaars/svg?seed=TomBaker',
        },
    ]
    db['community_contributors'].insert_many(community_contributors)
    print(f"✅ Inserted {len(community_contributors)} community contributors")

    print("\n🎉 Database seeded successfully!")
    print("   MongoDB database: localswap_db")
    print("   Collections: users, categories, exchanges, conversations, messages, skillloops, loop_stats, community_posts, community_events, community_contributors")


if __name__ == '__main__':
    seed()
