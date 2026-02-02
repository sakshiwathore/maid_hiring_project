from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.translation import gettext_lazy as _
from django.utils import translation
from django.core.mail import send_mail
from django.conf import settings

from .forms import MaidProfileForm
from .models import MaidProfile, Profile


# ==============================
# CONSTANTS
# ==============================
REGISTER_TEMPLATE = 'main/register.html'
LOGIN_TEMPLATE = 'main/login.html'
HOME_TEMPLATE = 'main/index.html'


# ==============================
# LANGUAGE SWITCH
# ==============================
def switch_language(request):
    if request.method == 'POST':
        language = request.POST.get('language')
        if language:
            translation.activate(language)
            request.session[translation.LANGUAGE_SESSION_KEY] = language

    next_url = (
        request.POST.get('next')
        or request.META.get('HTTP_REFERER')
        or '/'
    )
    return redirect(next_url)


# ==============================
# HOME
# ==============================
def home(request):
    return render(request, HOME_TEMPLATE)


# ==============================
# USER REGISTRATION
# ==============================
def register_view(request):
    if request.method != 'POST':
        return render(request, REGISTER_TEMPLATE)

    full_name = request.POST.get('full_name')
    email = request.POST.get('email')
    phone_number = request.POST.get('phone_number')
    password = request.POST.get('password')
    confirm_password = request.POST.get('confirm_password')
    role = request.POST.get('role')

    if password != confirm_password:
        messages.error(request, _("Passwords do not match."))
        return render(request, REGISTER_TEMPLATE)

    if User.objects.filter(username=email).exists():
        messages.error(request, _("Email already registered."))
        return render(request, REGISTER_TEMPLATE)

    user = User.objects.create_user(
        username=email,
        email=email,
        password=password
    )

    Profile.objects.create(
        user=user,
        full_name=full_name,
        phone_number=phone_number,
        role=role
    )

    messages.success(
        request,
        _("Account created successfully. Please sign in.")
    )
    return redirect('login')


# ==============================
# LOGIN
# ==============================
def login_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=email,
            password=password
        )

        if user:
            login(request, user)
            return redirect(
                'admin_dashboard'
                if user.is_staff
                else 'home'
            )

        messages.error(
            request,
            _("Invalid email or password.")
        )

    return render(request, LOGIN_TEMPLATE)


# ==============================
# LOGOUT
# ==============================
def logout_view(request):
    logout(request)
    return redirect('home')


# ==============================
# REGISTER MAID
# ==============================
@login_required
def register_maid(request):
    if MaidProfile.objects.filter(user=request.user).exists():
        messages.info(
            request,
            _("You have already registered as a maid.")
        )
        return redirect('home')

    if request.method == 'POST':
        form = MaidProfileForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():
            maid = form.save(commit=False)
            maid.user = request.user
            maid.status = 'pending'
            maid.save()

            if hasattr(request.user, 'profile'):
                request.user.profile.role = 'maid'
                request.user.profile.save()

            messages.success(
                request,
                _("Registered as Maid successfully. "
                  "Admin will verify your profile soon.")
            )
            return redirect('home')
    else:
        form = MaidProfileForm(
            initial={
                'email': request.user.email,
                'name': request.user.get_full_name()
                or request.user.username
            }
        )

    return render(
        request,
        'main/register_maid.html',
        {'form': form}
    )


# ==============================
# ADMIN DASHBOARD
# ==============================
@staff_member_required
def admin_dashboard(request):
    context = {
        'total_users': User.objects.filter(is_superuser=False).count(),
        'customers': Profile.objects.filter(role='customer').count(),
        'verified_maids': MaidProfile.objects.filter(status='verified').count(),
        'unverified_maids': MaidProfile.objects.filter(status='pending').count(),
    }
    return render(
        request,
        'main/admin/dashboard.html',
        context
    )


# ==============================
# ADMIN USER LIST
# ==============================
@staff_member_required
def admin_user_list(request, category):
    mapping = {
        'total': (
            User.objects.filter(is_superuser=False),
            _("Total Users")
        ),
        'customers': (
            User.objects.filter(profile__role='customer'),
            _("Customers")
        ),
        'verified': (
            User.objects.filter(maid_profile__status='verified'),
            _("Verified Maids")
        ),
        'unverified': (
            User.objects.filter(maid_profile__status='pending'),
            _("Unverified Maids")
        ),
    }

    users, title = mapping.get(category, ([], ""))

    return render(
        request,
        'main/admin/user_list.html',
        {
            'users_list': users,
            'title': title,
            'category': category
        }
    )
# ==============================
# ADMIN USER PROFILE
# ==============================
@staff_member_required
def admin_user_profile(request, user_id):
    user = get_object_or_404(User, id=user_id)

    profile = None
    maid_profile = None

    if hasattr(user, 'profile'):
        profile = user.profile

    if hasattr(user, 'maid_profile'):
        maid_profile = user.maid_profile

    return render(
        request,
        'main/admin/user_profile.html',
        {
            'user_obj': user,
            'profile': profile,
            'maid_profile': maid_profile,
        }
    )


# ==============================
# ADMIN MAID DETAIL
# ==============================
@staff_member_required
def admin_maid_detail(request, maid_id):
    maid = get_object_or_404(MaidProfile, id=maid_id)
    # Pre-process skills for template translation
    skill_map = dict(MaidProfile.SKILL_CHOICES)
    if maid.skills:
        maid.skills_list = [skill_map.get(s.strip(), s.strip()) for s in maid.skills.split(',')]
    else:
        maid.skills_list = []
    
    return render(
        request,
        'main/admin/maid_detail.html',
        {'maid': maid}
    )


# ==============================
# ADMIN APPROVE/REJECT MAID
# ==============================
@staff_member_required
def approve_maid(request, maid_id):
    if request.method == 'POST':
        maid = get_object_or_404(MaidProfile, id=maid_id)
        maid.status = 'verified'
        maid.save()
        messages.success(request, _("Maid registration approved successfully."))
    return redirect('admin_user_list', category='unverified')


@staff_member_required
def reject_maid(request, maid_id):
    if request.method == 'POST':
        maid = get_object_or_404(MaidProfile, id=maid_id)
        maid.status = 'rejected'
        maid.save()
        messages.warning(request, _("Maid registration rejected."))
    return redirect('admin_user_list', category='unverified')


# ==============================
# MAID LIST (CUSTOMER VIEW)
# ==============================
def maid_list_view(request):
    maids = MaidProfile.objects.filter(status='verified')

    # Filtering
    skill_filter = request.GET.get('skill')
    location_filter = request.GET.get('location')
    min_salary = request.GET.get('min_salary')
    max_salary = request.GET.get('max_salary')

    if skill_filter:
        maids = maids.filter(skills__icontains=skill_filter)
    if location_filter:
        maids = maids.filter(location__icontains=location_filter)
    if min_salary:
        maids = maids.filter(expected_salary__gte=min_salary)
    if max_salary:
        maids = maids.filter(expected_salary__lte=max_salary)

    # Pre-process skills for template
    skill_map = dict(MaidProfile.SKILL_CHOICES)
    for maid in maids:
        if maid.skills:
            maid.skills_list = [skill_map.get(s.strip(), s.strip()) for s in maid.skills.split(',')]
        else:
            maid.skills_list = []

    # Get distinct skills for filter dropdown
    # Using the choices from the model for consistency
    distinct_skills = MaidProfile.SKILL_CHOICES

    context = {
        'maids': maids,
        'distinct_skills': distinct_skills,
        'current_filters': {
            'skill': skill_filter,
            'location': location_filter,
            'min_salary': min_salary,
            'max_salary': max_salary,
        }
    }
    return render(request, 'main/maid_list.html', context)


# ==============================
# CUSTOMER MAID PROFILE
# ==============================
@login_required
def customer_maid_profile(request, maid_id):
    maid = get_object_or_404(MaidProfile, id=maid_id, status='verified')
    
    # Pre-process skills
    skill_map = dict(MaidProfile.SKILL_CHOICES)
    if maid.skills:
        maid.skills_list = [skill_map.get(s.strip(), s.strip()) for s in maid.skills.split(',')]
    else:
        maid.skills_list = []
    
    # Split name to get first_name for the template's button text
    if maid.name:
        maid.first_name = maid.name.split()[0]
    
    return render(
        request,
        'main/customer_maid_profile.html',
        {'maid': maid}
    )


