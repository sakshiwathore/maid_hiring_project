
import os
import django
from django.conf import settings
from django.template import Template, Context, Engine

# Configure minimal Django settings
if not settings.configured:
    settings.configure(
        TEMPLATES=[{
            'BACKEND': 'django.template.backends.django.DjangoTemplates',
            'DIRS': [r'e:/Internship_P_Working_V/maid_hiring_project/main/templates'],
            'APP_DIRS': True,
        }],
        INSTALLED_APPS=['main'],
    )
    django.setup()

# Mock objects
class MockProfile:
    full_name = "Test User"
    phone_number = "1234567890"

class MockUser:
    username = "testuser"
    email = "test@example.com"
    profile = MockProfile()
    maid_profile = None

# Read the template file content
template_path = r'e:/Internship_P_Working_V/maid_hiring_project/main/templates/main/admin/user_list.html'
with open(template_path, 'r', encoding='utf-8') as f:
    template_content = f.read()

try:
    # Try to parse the template
    # We use a primitive way to mimic inheritance by just compiling the string
    # But since it extends base.html, it needs the loader to find base.html.
    # So we use the Engine to get_template.
    
    engine = Engine.get_default()
    # We can't easily get_template by path unless it's in DIRS.
    # It is in DIRS.
    
    # We need to construct the relative path as Django would see it.
    # DIRS includes main/templates.
    # So the template is 'main/admin/user_list.html'
    
    t = engine.get_template('main/admin/user_list.html')
    
    print("Template parsed successfully.")
    
    # Render it
    ctx = {'users_list': [MockUser()], 'title': 'Test Title'}
    rendered = t.render(Context(ctx))
    
    # Check if {{ is in output
    if "{{ list_user" in rendered:
        print("FAILURE: Found raw template tags in output!")
        # Print snippet
        start = rendered.find("{{ list_user")
        print(rendered[start:start+100])
    else:
        print("SUCCESS: Template rendered without raw tags.")
        
except Exception as e:
    print(f"ERROR: {e}")
