from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.views.decorators.cache import never_cache
from .models import UserProfile
from urllib.parse import urlparse, parse_qs, unquote
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from .models import (UserProfile,
Client,Employee,Project,ProjectDetail, 
ProjectRoom,RoomWork,ProjectStageHistory, ProjectPayment,)

from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date
import json
from django.db.models import Sum
from django.contrib.auth import get_user_model
from django.db.models import Q









def home(request):
    return render(request, "home.html")

def logout_page(request):
    if request.method == "POST":
        logout(request)
        return redirect("home")

    return redirect("home")
@login_required
def client_profile(request):
    return render(request, "dashboards/client_profile.html")


def login_page(request):
    error = ""

    if request.method == "POST":
        username_or_email = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        User = get_user_model()

        # Username or Email மூலம் User-ஐ கண்டுபிடிக்க
        users = User.objects.filter(
            Q(username__iexact=username_or_email) |
            Q(email__iexact=username_or_email)
        ).distinct()

        # ஒரே ஒரு User மட்டும் match ஆனால் login செய்யலாம்
        if users.count() == 1:
            user_obj = users.first()

            user = authenticate(
                request,
                username=user_obj.username,
                password=password
            )
        else:
            user = None

        if user is not None:

            print("LOGIN SUCCESS")

            profile = getattr(user, "userprofile", None)

            if profile is None:
                print("PROFILE NOT FOUND")
                error = "User profile not found."

            elif profile.is_owneruser:
                print("OWNER TRUE")
                login(request, user)
                return redirect("owner_dashboard")

            elif profile.is_manageruser:
                print("MANAGER TRUE")
                login(request, user)
                return redirect("manager_dashboard")

            elif profile.is_sitemanageruser:
                print("SITE MANAGER TRUE")
                login(request, user)
                return redirect("sitepm_dashboard")

            elif profile.is_clientuser:
                print("CLIENT TRUE")
                login(request, user)
                return redirect("client_dashboard")

            else:
                print("NO ROLE")
                error = "User role not assigned."

        else:
            error = "Invalid username or password. Please try again."

    return render(request, "login.html", {"error": error})


@login_required
def owner_dashboard(request):

    # ==================================
    # 1. OWNER AUTHENTICATION
    # ==================================

    profile = request.user.userprofile

    if not profile.is_owneruser:
        return redirect('login')

    # ==================================
    # 2. DATABASE DATA
    # ==================================

    clients = Client.objects.all().order_by("-created_at")

    employees = Employee.objects.all().order_by("employee_name")

    projects = Project.objects.select_related(
        "client"
    ).order_by("-created_at")

    project_details = ProjectDetail.objects.all()

    # ==================================
    # 3. TOTAL PROJECT VALUE & PROFIT
    # ==================================

    project_financials = projects.aggregate(
        total_project_value=Sum("project_value"),
        total_project_profit=Sum("project_profit")
    )

    total_project_value = (
        project_financials["total_project_value"] or 0
    )

    total_project_profit = (
        project_financials["total_project_profit"] or 0
    )

    # ==================================
    # 4. PROJECT STATUS PROGRESS
    # ==================================

    progress_map = {
        "enquiry": 1,
        "quotation": 8,
        "site_visit": 25,
        "payment": 50,
        "3d_design": 63,
        "material_selection": 75,
        "execution": 90,
        "handover": 100,
    }

    # ==================================
    # 5. RECENT PROJECTS - LATEST 5
    # ==================================

    recent_projects = []

    latest_projects = projects[:5]

    for project in latest_projects:

        current_status = project.current_status

        progress = progress_map.get(
            current_status,
            0
        )

        recent_projects.append({

            "project_code": project.project_code,

            "client_name": (
                project.client.client_name
                if project.client else "N/A"
            ),

            "location": (
                project.location.title()
                if project.location else "N/A"
            ),

            "current_status": current_status,

            "status": project.get_current_status_display(),

            "progress": progress,

            "target_handover_date": project.target_handover_date,

        })

    # ==================================
    # 6. PROJECT TIMELINE
    # ==================================

    timeline_statuses = [
        {
            "key": "enquiry",
            "label": "Enquiry",
            "icon": "bi bi-chat-square-text",
            "class": "timeline-enquiry",
        },
        {
            "key": "quotation",
            "label": "Quotation",
            "icon": "bi bi-file-earmark-text",
            "class": "timeline-quotation",
        },
        {
            "key": "site_visit",
            "label": "Site Visit",
            "icon": "bi bi-geo-alt",
            "class": "timeline-site",
        },
        {
            "key": "payment",
            "label": "Payment",
            "icon": "bi bi-credit-card",
            "class": "timeline-payment",
        },
        {
            "key": "3d_design",
            "label": "3D Design",
            "icon": "bi bi-box",
            "class": "timeline-design",
        },
        {
            "key": "material_selection",
            "label": "Material Selection",
            "icon": "bi bi-palette",
            "class": "timeline-material",
        },
        {
            "key": "execution",
            "label": "Execution",
            "icon": "bi bi-tools",
            "class": "timeline-execution",
        },
        {
            "key": "handover",
            "label": "Handover",
            "icon": "bi bi-house-check",
            "class": "timeline-handover",
        },
    ]

    project_timeline = []

    for stage in timeline_statuses:

        count = projects.filter(
            current_status=stage["key"]
        ).count()

        if count > 0:

            project_timeline.append({

                "label": stage["label"],
                "count": count,
                "icon": stage["icon"],
                "class": stage["class"],

            })

    # ==================================
    # 7. PROJECT STATUS COUNTS
    # ==================================

    total_projects = projects.count()

    enquiry_count = projects.filter(
        current_status="enquiry"
    ).count()

    quotation_count = projects.filter(
        current_status="quotation"
    ).count()

    site_visit_count = projects.filter(
        current_status="site_visit"
    ).count()

    payment_count = projects.filter(
        current_status="payment"
    ).count()

    design_count = projects.filter(
        current_status="3d_design"
    ).count()

    material_count = projects.filter(
        current_status="material_selection"
    ).count()

    execution_count = projects.filter(
        current_status="execution"
    ).count()

    handover_count = projects.filter(
        current_status="handover"
    ).count()

    # ==================================
    # 8. DASHBOARD SUMMARY
    # ==================================

    completed_projects = handover_count

    ongoing_projects = total_projects - completed_projects

    # ==================================
    # 9. DASHBOARD CONTEXT
    # ==================================

    context = {

        # Database
        "clients": clients,
        "employees": employees,
        "projects": projects,
        "project_details": project_details,

        # General Counts
        "total_clients": clients.count(),
        "total_employees": employees.count(),
        "total_projects": total_projects,
        "total_details": project_details.count(),

        # Total Financial Values
        "total_project_value": total_project_value,
        "total_project_profit": total_project_profit,

        # Project Summary
        "ongoing_projects": ongoing_projects,
        "completed_projects": completed_projects,

        # Individual Status Counts
        "enquiry_count": enquiry_count,
        "quotation_count": quotation_count,
        "site_visit_count": site_visit_count,
        "payment_count": payment_count,
        "design_count": design_count,
        "material_count": material_count,
        "execution_count": execution_count,
        "handover_count": handover_count,

        # Recent Projects
        "recent_projects": recent_projects,
        "project_timeline": project_timeline,

    }

    # ==================================
    # 10. RENDER DASHBOARD
    # ==================================

    return render(
        request,
        "owner/dashboard.html",
        context
    )


@login_required(login_url='login')
@never_cache
def owner_project_map(request):

    # ==================================
    # 1. OWNER AUTHENTICATION
    # ==================================

    profile = request.user.userprofile

    if not profile.is_owneruser:
        return redirect('login')


    # ==================================
    # 2. DATABASE DATA
    # ==================================

    clients = Client.objects.all().order_by("-created_at")

    employees = Employee.objects.all().order_by("employee_name")

    projects = Project.objects.select_related(
        "client"
    ).order_by("-created_at")

    project_details = ProjectDetail.objects.all()


    # ==================================
    # 3. PROJECT STATUS PROGRESS
    # ==================================

    progress_map = {
        "enquiry": 1,
        "quotation": 8,
        "site_visit": 25,
        "payment": 50,
        "3d_design": 63,
        "material_selection": 75,
        "execution": 90,
        "handover": 100,
    }


    # ==================================
    # 4. RECENT PROJECTS - LATEST 5
    # ==================================

    recent_projects = []

    latest_projects = projects[:5]

    for project in latest_projects:

        current_status = project.current_status

        progress = progress_map.get(
            current_status,
            0
        )

        recent_projects.append({

            "project_code": project.project_code,

            "client_name": (
                project.client.client_name
                if project.client else "N/A"
            ),

           "location": project.location.title() if project.location else "N/A",

            "current_status": current_status,

            "status": project.get_current_status_display(),

            "progress": progress,

            "target_handover_date": project.target_handover_date,

        })

    # ==================================
    # PROJECT TIMELINE - DATABASE DATA
    # ==================================

    timeline_statuses = [
        {
            "key": "enquiry",
            "label": "Enquiry",
            "icon": "bi bi-chat-square-text",
            "class": "timeline-enquiry",
        },
        {
            "key": "quotation",
            "label": "Quotation",
            "icon": "bi bi-file-earmark-text",
            "class": "timeline-quotation",
        },
        {
            "key": "site_visit",
            "label": "Site Visit",
            "icon": "bi bi-geo-alt",
            "class": "timeline-site",
        },
        {
            "key": "payment",
            "label": "Payment",
            "icon": "bi bi-credit-card",
            "class": "timeline-payment",
        },
        {
            "key": "3d_design",
            "label": "3D Design",
            "icon": "bi bi-box",
            "class": "timeline-design",
        },
        {
            "key": "material_selection",
            "label": "Material Selection",
            "icon": "bi bi-palette",
            "class": "timeline-material",
        },
        {
            "key": "execution",
            "label": "Execution",
            "icon": "bi bi-tools",
            "class": "timeline-execution",
        },
        {
            "key": "handover",
            "label": "Handover",
            "icon": "bi bi-house-check",
            "class": "timeline-handover",
        },
    ]

    project_timeline = []

    for stage in timeline_statuses:

        count = projects.filter(
            current_status=stage["key"]
        ).count()

        # Show only stages that contain projects
        if count > 0:

            project_timeline.append({

                "label": stage["label"],
                "count": count,
                "icon": stage["icon"],
                "class": stage["class"],

            })
    # ==================================
    # 5. PROJECT STATUS COUNTS
    # ==================================

    total_projects = projects.count()

    enquiry_count = projects.filter(
        current_status="enquiry"
    ).count()

    quotation_count = projects.filter(
        current_status="quotation"
    ).count()

    site_visit_count = projects.filter(
        current_status="site_visit"
    ).count()

    payment_count = projects.filter(
        current_status="payment"
    ).count()

    design_count = projects.filter(
        current_status="3d_design"
    ).count()

    material_count = projects.filter(
        current_status="material_selection"
    ).count()

    execution_count = projects.filter(
        current_status="execution"
    ).count()

    handover_count = projects.filter(
        current_status="handover"
    ).count()


   
    completed_projects = handover_count

    ongoing_projects = total_projects - completed_projects

    others_count = total_projects - execution_count - design_count
    

    context = {

        # Database
        "clients": clients,
        "employees": employees,
        "projects": projects,
        "project_details": project_details,

        # General Counts
        "total_clients": clients.count(),
        "total_employees": employees.count(),
        "total_projects": total_projects,
        "total_details": project_details.count(),

        # Project Summary
        "ongoing_projects": ongoing_projects,
        "completed_projects": completed_projects,

        # Individual Status Counts
        "enquiry_count": enquiry_count,
        "quotation_count": quotation_count,
        "site_visit_count": site_visit_count,
        "payment_count": payment_count,
        "design_count": design_count,
        "material_count": material_count,
        "execution_count": execution_count,
        "handover_count": handover_count,
        "others_count": others_count,

        # Recent Projects
        "recent_projects": recent_projects,
        "project_timeline": project_timeline,

    }



    return render(request,"owner/projects_map.html",context)




@login_required(login_url='login')
@never_cache
def owner_projects(request):

    profile = getattr(request.user, "userprofile", None)

    if not profile or not profile.is_owneruser:
        return redirect('login')

    # ==================================
    # 1. CREATE NEW PROJECT - POST
    # ==================================

    if request.method == "POST":

        try:
            with transaction.atomic():

                # CLIENT DETAILS
                client_name = request.POST.get("client_name", "").strip()
                phone = request.POST.get("phone", "").strip()
                alternative_phone = request.POST.get("alternative_phone", "").strip()
                email = request.POST.get("email", "").strip()

                # PROJECT DETAILS
                project_type = request.POST.get("project_type", "").strip()
                property_type = request.POST.get("property_type", "").strip()
                location = request.POST.get("location", "").strip()
                google_map_link = request.POST.get("google_map_link", "").strip()

                area = request.POST.get("area_sqft", "").strip()
                budget = request.POST.get("budget", "").strip()
                message = request.POST.get("message", "").strip()

                # VALIDATION
                if not client_name:
                    raise ValueError("Client name is required.")

                if not phone:
                    raise ValueError("Phone number is required.")

                if not email:
                    raise ValueError("Email is required.")

                if not project_type:
                    raise ValueError("Project type is required.")

                if not property_type:
                    raise ValueError("Property type is required.")

                if not location:
                    raise ValueError("Location is required.")

                if not area:
                    raise ValueError("Area is required.")

                if not budget:
                    raise ValueError("Budget is required.")

                area_sqft = Decimal(area)

                if area_sqft <= 0:
                    raise ValueError("Area must be greater than zero.")

                # ROOM COUNTS
                bedroom_count = int(request.POST.get("bedroom_count") or 0)
                living_room_count = int(request.POST.get("living_room_count") or 0)
                kitchen_count = int(request.POST.get("kitchen_count") or 0)
                bathroom_count = int(request.POST.get("bathroom_count") or 0)

                if min(
                    bedroom_count,
                    living_room_count,
                    kitchen_count,
                    bathroom_count
                ) < 0:
                    raise ValueError("Room counts cannot be negative.")

                # ==================================
                # 2. CREATE CLIENT
                # ==================================

                client = Client.objects.create(
                    client_name=client_name,
                    phone=phone,
                    alternative_phone=alternative_phone,
                    email=email
                )

                # ==================================
                # 3. GENERATE PROJECT CODE
                # ==================================

                last_project = Project.objects.filter(
                    project_code__startswith="IBK-"
                ).order_by("-project_id").first()

                if last_project:
                    last_number = int(last_project.project_code.split("-")[1])
                    next_number = max(last_number + 1, 9)
                else:
                    next_number = 9

                project_code = f"IBK-{next_number:04d}"

                # ==================================
                # 4. CREATE PROJECT
                # ==================================

                project = Project.objects.create(
                    project_code=project_code,
                    client=client,
                    location=location,
                    google_map_link=google_map_link,
                    project_type=project_type,
                    area_sqft=area_sqft,
                    bedroom_count=bedroom_count,
                    living_room_count=living_room_count,
                    kitchen_count=kitchen_count,
                    bathroom_count=bathroom_count,
                    current_status="enquiry"
                )

                # ==================================
                # 5. SAVE ENQUIRY DETAILS
                # ==================================

                ProjectDetail.objects.create(
                    project=project,
                    detail_type="enquiry",
                    detail_data={
                        "property_type": property_type,
                        "budget": budget,
                        "message": message,
                        "source": "owner_created"
                    },
                    created_by=request.user
                )

            messages.success(
                request,
                f"{project.project_code} created successfully!"
            )

            return redirect("newproject")

        except (ValueError, InvalidOperation, TypeError) as error:

            messages.error(request, str(error))
            return redirect("newproject")

        except Exception as error:

            print("PROJECT CREATE ERROR:", repr(error))

            messages.error(
                request,
                "Project save failed. Check terminal for the error."
            )

            return redirect("newproject")

    # ==================================
    # 6. GET DATABASE DATA
    # ==================================

    clients = Client.objects.all().order_by("-created_at")

    employees = Employee.objects.all().order_by("employee_name")

    projects = (
        Project.objects
        .select_related("client")
        .prefetch_related("details")
        .order_by("-created_at")
    )

    project_details = ProjectDetail.objects.all().order_by("-created_at")

    # ==================================
    # 7. DETAIL TYPES
    # ==================================

    detail_key_map = {
        "room": "rooms",
        "scope": "scope",
        "assignment": "assignments",
        "status_history": "status_history",
        "site_visit": "site_visits",
        "quotation": "quotations",
        "payment": "payments",
        "design": "designs",
        "material": "materials",
        "execution_task": "execution_tasks",
        "document": "documents",
        "handover": "handover",
        "enquiry": "enquiries",
    }

    # ==================================
    # 8. BUILD CLIENT PROJECT JSON
    # ==================================

    all_database_json = {}

    for client in clients:

        client_key = f"CLI-{client.client_key.hex[:8]}"

        client_data = {
            "client_id": client.client_id,
            "name": client.client_name,
            "phone": client.phone,
            "alternative_phone": client.alternative_phone,
            "email": client.email,
            "projects": {}
        }

        for project in projects:

            if project.client_id != client.client_id:
                continue

            project_data = {
                "project_information": {
                    "project_type": project.project_type,
                    "location": project.location,
                    "google_map_link": project.google_map_link,
                    "area_sqft": project.area_sqft,
                    "bedroom_count": project.bedroom_count,
                    "living_room_count": project.living_room_count,
                    "kitchen_count": project.kitchen_count,
                    "bathroom_count": project.bathroom_count,
                    "current_status": project.current_status,
                    "enquiry_date": project.enquiry_date,
                    "project_start_date": project.project_start_date,
                    "target_handover_date": project.target_handover_date,
                    "actual_handover_date": project.actual_handover_date,
                },

                "rooms": [],
                "scope": [],
                "assignments": [],
                "status_history": [],
                "site_visits": [],
                "quotations": [],
                "payments": [],
                "designs": [],
                "materials": [],
                "execution_tasks": [],
                "documents": [],
                "handover": [],
                "enquiries": [],
            }

            for detail in project.details.all():

                key = detail_key_map.get(detail.detail_type)

                if key:
                    project_data[key].append({
                        "detail_id": detail.detail_id,
                        "data": detail.detail_data,
                        "created_by_id": detail.created_by_id,
                        "created_at": detail.created_at,
                        "updated_at": detail.updated_at,
                    })

            client_data["projects"][project.project_code] = project_data

        all_database_json[client_key] = client_data

    # ==================================
    # 9. PROJECT STATUS COUNTS
    # ==================================

    total_projects = projects.count()

    enquiry_count = projects.filter(current_status="enquiry").count()
    quotation_count = projects.filter(current_status="quotation").count()
    site_visit_count = projects.filter(current_status="site_visit").count()
    payment_count = projects.filter(current_status="payment").count()
    design_count = projects.filter(current_status="3d_design").count()
    material_count = projects.filter(current_status="material_selection").count()
    execution_count = projects.filter(current_status="execution").count()
    handover_count = projects.filter(current_status="handover").count()

    completed_projects = handover_count
    ongoing_projects = total_projects - completed_projects

    # ==================================
    # 10. PAGE CONTEXT
    # ==================================

    context = {
        "clients": clients,
        "employees": employees,
        "projects": projects,
        "project_details": project_details,

        "total_clients": clients.count(),
        "total_employees": employees.count(),
        "total_projects": total_projects,
        "total_details": project_details.count(),

        "ongoing_projects": ongoing_projects,
        "completed_projects": completed_projects,

        "enquiry_count": enquiry_count,
        "quotation_count": quotation_count,
        "site_visit_count": site_visit_count,
        "payment_count": payment_count,
        "design_count": design_count,
        "material_count": material_count,
        "execution_count": execution_count,
        "handover_count": handover_count,

        "all_database_json": all_database_json,
    }

    return render(request, "owner/projects.html", context)


@login_required(login_url='login')
@never_cache
@require_POST
def update_project_status(request, project_id):

    profile = request.user.userprofile

    # Owner permission check
    if not profile.is_owneruser:
        return redirect('login')

    # Get selected project
    project = get_object_or_404(
        Project,
        project_id=project_id
    )
    
    # Get new status from HTML form
    new_status = request.POST.get('current_status', '').strip()

    # Validate status using model choices
    valid_statuses = [
        choice[0]
        for choice in Project._meta.get_field(
            'current_status'
        ).choices
    ]

    if new_status not in valid_statuses:

        messages.error(request, "Invalid project status.")

        return redirect('owner_projects')

    # Update database
    old_status = project.current_status

    project.current_status = new_status
    project.save()

    messages.success(
        request,
        f"{project.project_code} status updated successfully!"
    )

    return redirect('owner_projects')



@login_required
def edit_project(request, project_id):

    project = get_object_or_404(
        Project.objects.select_related("client"),
        project_id=project_id
    )

    profile = getattr(request.user, "userprofile", None)

    if not profile or not profile.is_owneruser:
        messages.error(
            request,
            "You don't have permission to edit this project."
        )
        return redirect("login")

    client = project.client

    enquiry = (
        project.details.filter(detail_type="enquiry")
        .order_by("-created_at").first()
    )

    enquiry_data = (
        enquiry.detail_data.copy()
        if enquiry and enquiry.detail_data
        else {}
    )

    # Money values are rounded to whole numbers
    default_schedule = [
        ("Booking Advance", Decimal("10")),
        ("After 3D Design Approval", Decimal("20")),
        ("After Material Selection", Decimal("20")),
        ("Execution – 50% Completion", Decimal("20")),
        ("Execution – 100% Completion", Decimal("20")),
        ("Final Handover", Decimal("10")),
    ]

    # Create default payment schedule only once
    if not project.payment_schedule.exists():

        ProjectPayment.objects.bulk_create([
            ProjectPayment(
                project=project,
                milestone=name,
                percentage=percentage,
                amount=(
                    project.project_value * percentage / Decimal("100")
                ).quantize(Decimal("1"))
            )
            for name, percentage in default_schedule
        ])

    if request.method == "POST":

        try:
            with transaction.atomic():

                # -----------------------------------------
                # CLIENT DETAILS
                # -----------------------------------------

                client.client_name = request.POST.get(
                    "client_name", ""
                ).strip()

                client.phone = request.POST.get(
                    "phone", ""
                ).strip()

                client.alternative_phone = request.POST.get(
                    "alternative_phone", ""
                ).strip()

                email = request.POST.get(
                    "email", ""
                ).strip().lower()

                temporary_password = request.POST.get(
                    "temporary_password", ""
                ).strip()

                client.email = email or None

                # Client Login Account Creation
                if temporary_password:

                    if not email:
                        raise ValueError(
                            "Email address is required to create client login."
                        )

                    if len(temporary_password) < 8:
                        raise ValueError(
                            "Temporary password must contain at least 8 characters."
                        )

                    User = get_user_model()

                    if client.user_id is None:

                        if User.objects.filter(
                            email__iexact=email
                        ).exists():
                            raise ValueError(
                                "This email already belongs to another account."
                            )

                        user = User.objects.create_user(
                            username=email,
                            email=email,
                            password=temporary_password
                        )

                        UserProfile.objects.create(
                            user=user,
                            is_clientuser=True
                        )

                        client.user = user

                    else:

                        user = client.user
                        user.email = email
                        user.username = email
                        user.set_password(temporary_password)
                        user.save()

                        profile, created = UserProfile.objects.get_or_create(
                            user=user,
                            defaults={"is_clientuser": True}
                        )

                        if not profile.is_clientuser:
                            profile.is_clientuser = True
                            profile.save(
                                update_fields=["is_clientuser"]
                            )

                if not client.client_name or not client.phone:
                    raise ValueError(
                        "Client name and phone are required."
                    )

                client.save()

                # -----------------------------------------
                # PROJECT DETAILS
                # -----------------------------------------

                old_status = project.current_status

                project.location = request.POST.get(
                    "location", ""
                ).strip()

                project.google_map_link = request.POST.get(
                    "google_map_link", ""
                ).strip()

                project.project_type = request.POST.get(
                    "project_type", ""
                ).strip()

                area = request.POST.get(
                    "area_sqft", ""
                ).strip()

                # Area remains decimal
                project.area_sqft = Decimal(area) if area else None

                # Project value - whole number
                project.project_value = Decimal(
                    request.POST.get("project_value") or "0"
                ).quantize(Decimal("1"))

                # Project profit - whole number
                project.project_profit = Decimal(
                    request.POST.get("project_profit") or "0"
                ).quantize(Decimal("1"))

                if (
                    project.project_value < 0
                    or project.project_profit < 0
                ):
                    raise ValueError(
                        "Project value and profit cannot be negative."
                    )

                project.bedroom_count = int(
                    request.POST.get("bedroom_count") or 0
                )

                project.living_room_count = int(
                    request.POST.get("living_room_count") or 0
                )

                project.kitchen_count = int(
                    request.POST.get("kitchen_count") or 0
                )

                project.bathroom_count = int(
                    request.POST.get("bathroom_count") or 0
                )

                status = request.POST.get("current_status")

                if status not in dict(Project.PROJECT_STATUS):
                    raise ValueError("Invalid project status.")

                project.current_status = status

                project.enquiry_date = (
                    parse_date(
                        request.POST.get("enquiry_date", "")
                    ) or project.enquiry_date
                )

                project.project_start_date = parse_date(
                    request.POST.get("project_start_date", "")
                )

                project.target_handover_date = parse_date(
                    request.POST.get("target_handover_date", "")
                )

                project.actual_handover_date = parse_date(
                    request.POST.get("actual_handover_date", "")
                )

                latitude = request.POST.get(
                    "latitude", ""
                ).strip()

                longitude = request.POST.get(
                    "longitude", ""
                ).strip()

                # Coordinates remain decimal
                project.latitude = (
                    Decimal(latitude) if latitude else None
                )

                project.longitude = (
                    Decimal(longitude) if longitude else None
                )

                project.save()

                # -----------------------------------------
                # STAGE HISTORY
                # -----------------------------------------

                if old_status != status:

                    history = (
                        project.stage_history
                        .order_by("-history_id")
                        .first()
                    )

                    if history and history.stage == status:
                        history.changed_by = request.user
                        history.save(
                            update_fields=["changed_by"]
                        )

                # -----------------------------------------
                # ENQUIRY DETAILS
                # -----------------------------------------

                enquiry_data = (
                    enquiry.detail_data.copy()
                    if enquiry and enquiry.detail_data
                    else {}
                )

                enquiry_data.update({
                    "property_type": request.POST.get(
                        "property_type", ""
                    ),
                    "budget": request.POST.get(
                        "budget", ""
                    ),
                    "message": request.POST.get(
                        "message", ""
                    ),
                })

                if enquiry:

                    enquiry.detail_data = enquiry_data
                    enquiry.created_by = (
                        enquiry.created_by or request.user
                    )
                    enquiry.save()

                else:

                    ProjectDetail.objects.create(
                        project=project,
                        detail_type="enquiry",
                        detail_data=enquiry_data,
                        created_by=request.user
                    )

                # -----------------------------------------
                # PAYMENT SCHEDULE
                # -----------------------------------------

                payment_json = json.loads(
                    request.POST.get("payments_json", "[]")
                )

                if not isinstance(payment_json, list) or not payment_json:
                    raise ValueError(
                        "Payment schedule is missing. Refresh and try again."
                    )

                total_percentage = sum(
                    (
                        Decimal(str(item.get("percentage") or "0"))
                        for item in payment_json
                    ),
                    Decimal("0")
                )

                if total_percentage != Decimal("100"):
                    raise ValueError(
                        "Payment percentages must total exactly 100%."
                    )

                existing_payment_ids = set()

                for item in payment_json:

                    milestone = str(
                        item.get("milestone", "")
                    ).strip()

                    if not milestone:
                        raise ValueError(
                            "Payment milestone name is required."
                        )

                    # Percentage can remain decimal
                    percentage = Decimal(
                        str(item.get("percentage") or "0")
                    )

                    # Paid amount - whole number
                    paid_amount = Decimal(
                        str(item.get("paid_amount") or "0")
                    ).quantize(Decimal("1"))

                    if percentage < 0 or paid_amount < 0:
                        raise ValueError(
                            "Percentage and paid amount cannot be negative."
                        )

                    # Payment amount - whole number
                    amount = (
                        project.project_value
                        * percentage
                        / Decimal("100")
                    ).quantize(Decimal("1"))

                    pay_status = item.get("status", "pending")

                    if pay_status not in dict(
                        ProjectPayment.PAYMENT_STATUS
                    ):
                        raise ValueError("Invalid payment status.")

                    if paid_amount > amount:
                        raise ValueError(
                            f"Paid amount cannot exceed {milestone} amount."
                        )

                    payment_id = item.get("payment_id")

                    if payment_id:

                        payment = get_object_or_404(
                            ProjectPayment,
                            payment_id=payment_id,
                            project=project
                        )

                    else:
                        payment = ProjectPayment(project=project)

                    payment.milestone = milestone
                    payment.percentage = percentage
                    payment.amount = amount
                    payment.paid_amount = paid_amount
                    payment.status = pay_status

                    payment.payment_date = parse_date(
                        item.get("payment_date", "")
                    )

                    payment.payment_mode = item.get(
                        "payment_mode", ""
                    )

                    payment.transaction_reference = item.get(
                        "transaction_reference", ""
                    )

                    payment.remarks = item.get("remarks", "")

                    payment.save()

                    existing_payment_ids.add(
                        str(payment.payment_id)
                    )

                ProjectPayment.objects.filter(
                    project=project
                ).exclude(
                    payment_id__in=existing_payment_ids
                ).delete()

                # -----------------------------------------
                # ROOMS + WORKS
                # -----------------------------------------

                if "rooms_json" not in request.POST:
                    raise ValueError(
                        "Room data was not submitted. Please refresh and try again."
                    )

                rooms_data = json.loads(
                    request.POST.get("rooms_json", "[]")
                )

                if not isinstance(rooms_data, list):
                    raise ValueError("Invalid room data.")

                submitted_room_ids = set()

                for room_data in rooms_data:

                    room_name = str(
                        room_data.get("room_name", "")
                    ).strip()

                    if not room_name:
                        raise ValueError("Room name is required.")

                    room_id = room_data.get("room_id")

                    # Existing Room
                    if room_id:

                        room = get_object_or_404(
                            ProjectRoom,
                            room_id=room_id,
                            project=project
                        )

                        room.room_name = room_name
                        room.room_type = room_data.get(
                            "room_type", ""
                        )
                        room.floor = room_data.get(
                            "floor", ""
                        )
                        room.description = room_data.get(
                            "description", ""
                        )

                        room.save()

                    # New Room
                    else:

                        room = ProjectRoom.objects.create(
                            project=project,
                            room_name=room_name,
                            room_type=room_data.get(
                                "room_type", ""
                            ),
                            floor=room_data.get(
                                "floor", ""
                            ),
                            description=room_data.get(
                                "description", ""
                            )
                        )

                    submitted_room_ids.add(str(room.room_id))

                    works_data = room_data.get("works", [])

                    if not isinstance(works_data, list):
                        raise ValueError(
                            f"Invalid works data in {room_name}."
                        )

                    submitted_work_ids = set()

                    valid_work_statuses = dict(
                        RoomWork.WORK_STATUS
                    )

                    room_total_sqft = Decimal("0.00")
                    room_total_amount = Decimal("0")

                    for work_data in works_data:

                        work_name = str(
                            work_data.get("work_name", "")
                        ).strip()

                        if not work_name:
                            raise ValueError(
                                f"Work name is required in {room_name}."
                            )

                        work_status = work_data.get(
                            "status", "not_started"
                        )

                        if work_status not in valid_work_statuses:
                            raise ValueError(
                                "Invalid room work status."
                            )

                        # ---------------------------------
                        # WORK HEIGHT, WIDTH AND RATE
                        # ---------------------------------

                        # Height and width remain decimal
                        height = Decimal(
                            str(work_data.get("height") or "0")
                        )

                        width = Decimal(
                            str(work_data.get("width") or "0")
                        )

                        # Rate per sqft - whole number
                        rate_per_sqft = Decimal(
                            str(work_data.get("rate_per_sqft") or "0")
                        ).quantize(Decimal("1"))

                        if height < 0 or width < 0:
                            raise ValueError(
                                "Work dimensions cannot be negative."
                            )

                        if rate_per_sqft < 0:
                            raise ValueError(
                                "Work rate cannot be negative."
                            )

                        # Calculate Sq.ft using H x W
                        if height > 0 and width > 0:

                            work_sqft = (
                                height * width
                            ).quantize(Decimal("0.01"))

                        else:

                            # Manual Sq.ft if H/W are not entered
                            work_sqft = Decimal(
                                str(
                                    work_data.get("area_sqft") or "0"
                                )
                            )

                        if work_sqft < 0:
                            raise ValueError(
                                "Work square feet cannot be negative."
                            )

                        # Work amount - whole number
                        work_amount = (
                            work_sqft * rate_per_sqft
                        ).quantize(Decimal("1"))

                        # ---------------------------------
                        # CREATE / UPDATE WORK
                        # ---------------------------------

                        work_id = work_data.get("work_id")

                        if work_id:

                            work = get_object_or_404(
                                RoomWork,
                                work_id=work_id,
                                room=room
                            )

                        else:

                            work = RoomWork(room=room)

                        work.work_name = work_name

                        work.work_description = work_data.get(
                            "work_description", ""
                        )

                        work.height = height
                        work.width = width
                        work.area_sqft = work_sqft
                        work.rate_per_sqft = rate_per_sqft

                        work.status = work_status

                        work.start_date = parse_date(
                            work_data.get("start_date", "")
                        )

                        work.completed_date = parse_date(
                            work_data.get("completed_date", "")
                        )

                        work.remarks = work_data.get(
                            "remarks", ""
                        )

                        work.save()

                        submitted_work_ids.add(
                            str(work.work_id)
                        )

                        # Room totals
                        room_total_sqft += work_sqft
                        room_total_amount += work_amount

                    # Delete removed works
                    RoomWork.objects.filter(
                        room=room
                    ).exclude(
                        work_id__in=submitted_work_ids
                    ).delete()

                    # Save room total Sq.ft
                    room.area_sqft = room_total_sqft

                    room.save(
                        update_fields=["area_sqft"]
                    )

                # Delete removed rooms
                ProjectRoom.objects.filter(
                    project=project
                ).exclude(
                    room_id__in=submitted_room_ids
                ).delete()

            messages.success(
                request,
                "Project and payment schedule updated successfully!"
            )

            return redirect(
                "project_update",
                project_id=project.project_id
            )

        except (
            ValueError,
            InvalidOperation,
            TypeError,
            json.JSONDecodeError
        ) as error:

            messages.error(
                request,
                f"Unable to update project: {error}"
            )

    # -----------------------------------------
    # GET: LOAD ROOMS AND WORKS
    # -----------------------------------------

    rooms = (
        ProjectRoom.objects
        .filter(project=project)
        .prefetch_related("works")
        .order_by("room_id")
    )

    # Calculate room amount for displaying in template
    for room in rooms:

        room_total_amount = Decimal("0")

        for work in room.works.all():

            work_amount = (
                Decimal(str(work.area_sqft or 0)) *
                Decimal(str(work.rate_per_sqft or 0))
            ).quantize(Decimal("1"))

            room_total_amount += work_amount

        room.total_amount = room_total_amount

    stage_history = (
        project.stage_history
        .select_related("changed_by")
        .order_by("changed_at", "history_id")
    )

    payment_schedule = project.payment_schedule.all()

    context = {
        "project": project,
        "client": client,
        "enquiry_data": enquiry_data,
        "status_choices": Project.PROJECT_STATUS,
        "rooms": rooms,
        "stage_history": stage_history,
        "payment_schedule": payment_schedule,
    }

    return render(
        request,
        "owner/edit_project.html",
        context
    )


@login_required
def project_update(request, project_id):

    
    # -----------------------------------------
    # GET PROJECT
    # -----------------------------------------

    project = get_object_or_404(
        Project.objects.select_related("client"),
        project_id=project_id
    )

    # -----------------------------------------
    # OWNER PERMISSION
    # -----------------------------------------

    profile = getattr(request.user, "userprofile", None)

    if not profile or not profile.is_owneruser:

        messages.error(
            request,
            "You don't have permission to edit this project."
        )

        return redirect("login")

    client = project.client

    # -----------------------------------------
    # PROJECT PROGRESS
    # -----------------------------------------

    progress_map = {
        "enquiry": 1,
        "quotation": 8,
        "site_visit": 25,
        "payment": 50,
        "3d_design": 63,
        "material_selection": 75,
        "execution": 90,
        "handover": 100,
    }

    # -----------------------------------------
    # LATEST ENQUIRY DETAILS
    # -----------------------------------------

    enquiry = (
        project.details
        .filter(detail_type="enquiry")
        .order_by("-created_at")
        .first()
    )

    enquiry_data = (
        enquiry.detail_data.copy()
        if enquiry and enquiry.detail_data
        else {}
    )

    # -----------------------------------------
    # LOAD EXISTING QUOTATION
    # -----------------------------------------

    quotation_obj = (
        ProjectDetail.objects
        .filter(
            project=project,
            detail_type="quotation"
        )
        .order_by("-created_at")
        .first()
    )

    quotation_data = (
        quotation_obj.detail_data.copy()
        if quotation_obj and quotation_obj.detail_data
        else {}
    )

    # -----------------------------------------
    # POST UPDATE
    # -----------------------------------------

    if request.method == "POST":

        try:

            with transaction.atomic():

                # =====================================
                # 01. CLIENT DETAILS
                # =====================================

                client.client_name = request.POST.get(
                    "client_name",
                    client.client_name
                ).strip()

                client.phone = request.POST.get(
                    "phone",
                    client.phone
                ).strip()

                client.alternative_phone = request.POST.get(
                    "alternative_phone",
                    client.alternative_phone or ""
                ).strip()

                client.email = request.POST.get(
                    "email",
                    client.email or ""
                ).strip() or None

                if not client.client_name or not client.phone:

                    raise ValueError(
                        "Client name and phone are required."
                    )

                client.save()

                # =====================================
                # 02. PROJECT DETAILS
                # =====================================

                project.project_code = request.POST.get(
                    "project_code",
                    project.project_code
                ).strip()

                project.location = request.POST.get(
                    "location",
                    project.location or ""
                ).strip()

                project.google_map_link = request.POST.get(
                    "google_map_link",
                    project.google_map_link or ""
                ).strip()

                project.project_type = request.POST.get(
                    "project_type",
                    project.project_type or ""
                ).strip()

                area = request.POST.get(
                    "area_sqft",
                    ""
                ).strip()

                project.area_sqft = (
                    Decimal(area)
                    if area else None
                )

                # =====================================
                # 03. ROOM COUNTS
                # =====================================

                project.bedroom_count = int(
                    request.POST.get(
                        "bedroom_count",
                        project.bedroom_count or 0
                    ) or 0
                )

                project.living_room_count = int(
                    request.POST.get(
                        "living_room_count",
                        project.living_room_count or 0
                    ) or 0
                )

                project.kitchen_count = int(
                    request.POST.get(
                        "kitchen_count",
                        project.kitchen_count or 0
                    ) or 0
                )

                project.bathroom_count = int(
                    request.POST.get(
                        "bathroom_count",
                        project.bathroom_count or 0
                    ) or 0
                )

                # =====================================
                # 04. PROJECT STATUS
                # =====================================

                status = request.POST.get(
                    "current_status",
                    project.current_status
                )

                valid_statuses = dict(
                    Project.PROJECT_STATUS
                )

                if status not in valid_statuses:

                    raise ValueError(
                        "Invalid project status."
                    )

                project.current_status = status

                # =====================================
                # 05. PROJECT DATES
                # =====================================

                project.enquiry_date = (
                    parse_date(
                        request.POST.get("enquiry_date", "")
                    )
                    or project.enquiry_date
                )

                project.project_start_date = parse_date(
                    request.POST.get(
                        "project_start_date",
                        ""
                    )
                )

                project.target_handover_date = parse_date(
                    request.POST.get(
                        "target_handover_date",
                        ""
                    )
                )

                project.actual_handover_date = parse_date(
                    request.POST.get(
                        "actual_handover_date",
                        ""
                    )
                )

                # =====================================
                # 06. MAP COORDINATES
                # =====================================

                latitude = request.POST.get(
                    "latitude",
                    ""
                ).strip()

                longitude = request.POST.get(
                    "longitude",
                    ""
                ).strip()

                project.latitude = (
                    Decimal(latitude)
                    if latitude else None
                )

                project.longitude = (
                    Decimal(longitude)
                    if longitude else None
                )

                # Save project
                project.save()

                # =====================================
                # 07. ENQUIRY JSON DETAILS
                # =====================================

                enquiry_data = (
                    enquiry.detail_data.copy()
                    if enquiry and enquiry.detail_data
                    else {}
                )

                enquiry_data.update({

                    "property_type": request.POST.get(
                        "property_type",
                        ""
                    ),

                    "budget": request.POST.get(
                        "budget",
                        ""
                    ),

                    "message": request.POST.get(
                        "message",
                        ""
                    ),

                })

                if enquiry:

                    enquiry.detail_data = enquiry_data

                    enquiry.save(
                        update_fields=["detail_data"]
                    )

                else:

                    ProjectDetail.objects.create(
                        project=project,
                        detail_type="enquiry",
                        detail_data=enquiry_data,
                        created_by=request.user
                    )

                # =====================================
                # 08. SAVE EDITABLE QUOTATION
                # =====================================

                quotation_json = request.POST.get(
                    "quotation_json",
                    ""
                ).strip()

                if quotation_json:

                    quotation_rows = json.loads(
                        quotation_json
                    )

                    if not isinstance(quotation_rows, list):

                        raise ValueError(
                            "Invalid quotation data."
                        )

                    cleaned_rows = []

                    for row in quotation_rows:

                        work_name = str(
                            row.get("work_name", "")
                        ).strip()

                        if not work_name:
                            continue

                        sqft = Decimal(
                            str(row.get("sqft") or "0")
                        )

                        rate = Decimal(
                            str(row.get("rate") or "0")
                        )

                        if sqft < 0 or rate < 0:

                            raise ValueError(
                                "Quotation sqft and rate cannot be negative."
                            )

                        amount = (
                            sqft * rate
                        ).quantize(Decimal("1"))

                        cleaned_rows.append({

                            "work_id": row.get("work_id"),

                            "room_name": str(
                                row.get("room_name", "")
                            ),

                            "work_name": work_name,

                            "sqft": str(sqft),

                            "rate": str(
                                rate.quantize(Decimal("1"))
                            ),

                            "amount": str(amount),

                        })

                    # =================================
                    # QUOTATION CALCULATIONS
                    # =================================

                    subtotal = sum(
                        (
                            Decimal(row["amount"])
                            for row in cleaned_rows
                        ),
                        Decimal("0")
                    )

                    discount = Decimal(
                        str(
                            request.POST.get(
                                "quotation_discount"
                            ) or "0"
                        )
                    ).quantize(Decimal("1"))

                    transport = Decimal(
                        str(
                            request.POST.get(
                                "quotation_transport"
                            ) or "0"
                        )
                    ).quantize(Decimal("1"))

                    gst_percentage = Decimal(
                        str(
                            request.POST.get(
                                "quotation_gst"
                            ) or "18"
                        )
                    )

                    if discount < 0 or transport < 0:

                        raise ValueError(
                            "Discount and transport cannot be negative."
                        )

                    if gst_percentage < 0:

                        raise ValueError(
                            "GST percentage cannot be negative."
                        )

                    taxable_amount = max(
                        subtotal - discount + transport,
                        Decimal("0")
                    )

                    gst_amount = (
                        taxable_amount
                        * gst_percentage
                        / Decimal("100")
                    ).quantize(Decimal("1"))

                    grand_total = (
                        taxable_amount + gst_amount
                    )

                    # =================================
                    # QUOTATION JSON
                    # =================================

                    quotation_data = {

                        "items": cleaned_rows,

                        "subtotal": str(subtotal),

                        "discount": str(discount),

                        "extra_transport": str(transport),

                        "gst_percentage": str(
                            gst_percentage
                        ),

                        "gst_amount": str(gst_amount),

                        "total_quotation": str(
                            grand_total
                        ),

                        "remarks": request.POST.get(
                            "quotation_remarks",
                            ""
                        ),

                    }

                    # =================================
                    # CREATE / UPDATE QUOTATION
                    # =================================

                    if quotation_obj:

                        quotation_obj.detail_data = quotation_data

                        quotation_obj.save(
                            update_fields=[
                                "detail_data",
                                "updated_at"
                            ]
                        )

                    else:

                        quotation_obj = ProjectDetail.objects.create(

                            project=project,

                            detail_type="quotation",

                            detail_data=quotation_data,

                            created_by=request.user

                        )

            messages.success(
                request,
                "Project and quotation updated successfully!"
            )

            return redirect(
                "project_update",
                project_id=project.project_id
            )

        except (
            ValueError,
            TypeError,
            InvalidOperation,
            ArithmeticError,
            json.JSONDecodeError
        ) as error:

            messages.error(
                request,
                f"Unable to update project: {error}"
            )
    # =========================================
    # ROOM-WISE EXECUTION STATISTICS
    # =========================================

    project_rooms_data = []

    total_rooms = 0
    total_works = 0

    completed_works = 0
    in_progress_works = 0
    pending_works = 0

    execution_progress = 0

    execution_updates = []
    # =========================================
    # 09. PROJECT ROOMS + ROOM WORKS
    # =========================================

    # =========================================
    # 09. PROJECT ROOMS + ROOM WORKS
    # =========================================

    rooms = (
        ProjectRoom.objects
        .filter(project=project)
        .prefetch_related("works")
        .order_by("room_id")
    )

    project_rooms_data = []

    total_rooms = 0
    total_works = 0

    completed_works = 0
    in_progress_works = 0
    pending_works = 0

    execution_progress = 0

    execution_updates = []

    for room in rooms:

        room_works_data = []

        for work in room.works.all():

            # -------------------------------------
            # WORK STATUS
            # -------------------------------------

            work_status = (
                work.status or ""
            ).strip().lower()

            # -------------------------------------
            # WORK DETAILS
            # -------------------------------------

            area = (
                Decimal(str(work.area_sqft))
                if work.area_sqft is not None
                else Decimal("0")
            )

            rate = (
                Decimal(str(work.rate_per_sqft))
                if work.rate_per_sqft is not None
                else Decimal("0")
            )

            total_amount = (
                area * rate
            ).quantize(Decimal("1"))

            work_data = {

                "work_id": work.work_id,

                "work_name": work.work_name,

                "work_name_display": (
                    (work.work_name or "")
                    .replace("_", " ")
                    .title()
                ),

                "work_description": (
                    work.work_description or ""
                ),

                "height": (
                    str(work.height)
                    if work.height is not None
                    else "0"
                ),

                "width": (
                    str(work.width)
                    if work.width is not None
                    else "0"
                ),

                "area_sqft": str(area),

                "rate_per_sqft": str(rate),

                "total_amount": str(total_amount),

                "status": work_status,

                "start_date": (
                    work.start_date.isoformat()
                    if work.start_date else None
                ),

                "completed_date": (
                    work.completed_date.isoformat()
                    if work.completed_date else None
                ),

                "remarks": work.remarks or "",

            }

            room_works_data.append(work_data)

            # -------------------------------------
            # WORK STATUS COUNTS
            # -------------------------------------

            if work_status == "completed":

                completed_works += 1

            elif work_status == "in_progress":

                in_progress_works += 1

            else:

                pending_works += 1

            # -------------------------------------
            # RECENT EXECUTION UPDATES
            # -------------------------------------

            if work.remarks:

                update_date = (
                    work.completed_date
                    or work.start_date
                )

                execution_updates.append({

                    "room_name": room.room_name,

                    "work_name": work.work_name,

                    "work_name_display": (
                        (work.work_name or "")
                        .replace("_", " ")
                        .title()
                    ),

                    "status": work_status,

                    "remarks": work.remarks,

                    "start_date": work.start_date,

                    "completed_date": work.completed_date,

                    "update_date": update_date,

                })

        # =====================================
        # ROOM PROGRESS
        # =====================================

        room_total_works = len(room_works_data)

        room_completed_works = sum(
            1
            for work in room_works_data
            if work["status"] == "completed"
        )

        room_progress = (
            round(
                room_completed_works
                / room_total_works
                * 100
            )
            if room_total_works
            else 0
        )

        # =====================================
        # ROOM DATA
        # =====================================

        project_rooms_data.append({

            "room_id": room.room_id,

            "room_name": room.room_name,

            "room_type": room.room_type,

            "area_sqft": (
                str(room.area_sqft)
                if room.area_sqft is not None
                else "0"
            ),

            "floor": room.floor,

            "description": room.description or "",

            "works_count": room_total_works,

            "completed_works": room_completed_works,

            "progress_percentage": room_progress,

            "works": room_works_data,

        })


    # =========================================
    # 10. TOTAL EXECUTION STATISTICS
    # =========================================

    total_rooms = len(project_rooms_data)

    total_works = sum(
        room["works_count"]
        for room in project_rooms_data
    )

    execution_progress = (
        round(
            completed_works
            / total_works
            * 100
        )
        if total_works
        else 0
    )


    # =========================================
    # 11. RECENT EXECUTION UPDATES
    # =========================================

    execution_updates.sort(
        key=lambda item: (
            item["update_date"].isoformat()
            if item["update_date"]
            else ""
        ),
        reverse=True
    )

    execution_updates = execution_updates[:4]

    # =========================================
    # 10. QUOTATION ROWS FROM ROOM WORKS
    # =========================================

    saved_items = quotation_data.get(
        "items",
        []
    )

    saved_work_map = {

        str(item.get("work_id")): item

        for item in saved_items

        if item.get("work_id")

    }

    quotation_rows = []

    rooms_for_quotation = (
        ProjectRoom.objects
        .filter(project=project)
        .prefetch_related("works")
        .order_by("room_id")
    )

    for room in rooms_for_quotation:

        for work in room.works.all():

            saved_item = saved_work_map.get(
                str(work.work_id),
                {}
            )

            # If quotation was edited, use saved values.
            # Otherwise use original RoomWork values.

            sqft = saved_item.get(
                "sqft",
                str(work.area_sqft or 0)
            )

            rate = saved_item.get(
                "rate",
                str(work.rate_per_sqft or 0)
            )

            work_name = saved_item.get(
                "work_name",
                work.work_name
            )

            room_name = saved_item.get(
                "room_name",
                room.room_name
            )

            amount = (
                Decimal(str(sqft or 0))
                * Decimal(str(rate or 0))
            ).quantize(Decimal("1"))

            quotation_rows.append({

                "work_id": work.work_id,

                "room_name": room_name,

                "work_name": work_name,

                "sqft": str(sqft),

                "rate": str(rate),

                "amount": str(amount),

            })

    # =========================================
    # 11. MANUALLY ADDED QUOTATION ROWS
    # =========================================

    for item in saved_items:

        if not item.get("work_id"):

            quotation_rows.append(item)

    # =========================================
    # 12. PROJECT STAGE HISTORY
    # =========================================

    stage_history = list(
        project.stage_history.order_by(
            "changed_at"
        )
    )

    stage_date_map = {}

    for history in stage_history:

        stage_date_map[history.stage] = (
            history.changed_at
        )

    stage_milestones = []

    for stage_value, stage_label in Project.PROJECT_STATUS:

        if stage_value == "enquiry":

            changed_at = project.created_at

        else:

            changed_at = stage_date_map.get(
                stage_value
            )

        stage_milestones.append({

            "stage": stage_value,

            "label": stage_label,

            "changed_at": changed_at,

            "is_current": (
                stage_value == project.current_status
            ),

            "is_completed": (
                changed_at is not None
                and stage_value != project.current_status
            ),

        })

    # =========================================
    # 13. PAYMENT DETAILS
    # =========================================

    payment_schedule = (
        ProjectPayment.objects
        .filter(project=project)
        .order_by("payment_id")
    )

    project_value = (
        getattr(
            project,
            "project_value",
            Decimal("0")
        ) or Decimal("0")
    )

    project_profit = (
        getattr(
            project,
            "project_profit",
            Decimal("0")
        ) or Decimal("0")
    )

    total_paid = sum(

        (

            payment.paid_amount

            if (
                payment.paid_amount is not None
                and payment.paid_amount > 0
            )

            else (

                payment.amount

                if (
                    (payment.status or "").strip().lower()
                    == "paid"
                )

                else Decimal("0")

            )

        )

        for payment in payment_schedule

    )

    total_payment_amount = sum(

        (

            payment.amount

            if payment.amount is not None

            else Decimal("0")

        )

        for payment in payment_schedule

    )

    pending_amount = (
        total_payment_amount - total_paid
    )

    payment_received_percentage = (

        min(
            (
                total_paid
                / project_value
                * Decimal("100")
            ),
            Decimal("100")
        )

        if project_value and project_value > 0

        else Decimal("0")

    )

    pending_payment_count = (
        payment_schedule
        .exclude(status__iexact="Paid")
        .count()
    )

    paid_amount = total_paid

    balance_amount = max(
        project_value - paid_amount,
        Decimal("0")
    )

    # =========================================
    # 14. FINAL CONTEXT
    # =========================================

    progress = progress_map.get(
        project.current_status,
        0
    )

    context = {

        # Project and Client
        "project": project,

        "client": client,

        "progress": progress,

        "enquiry_data": enquiry_data,

        "status_choices": Project.PROJECT_STATUS,

       # =========================================
        # ROOMS AND WORKS
        # =========================================

        "project_rooms_data": project_rooms_data,

        "total_rooms": total_rooms,

        "total_works": total_works,

        # =========================================
        # EXECUTION STATISTICS
        # =========================================

        "execution_progress": execution_progress,

        "completed_works": completed_works,

        "in_progress_works": in_progress_works,

        "pending_works": pending_works,

        "execution_updates": execution_updates,

        # Quotation
        "quotation_data": quotation_data,

        "quotation_rows": quotation_rows,

        # Stage History
        "stage_history": stage_history,

        "stage_milestones": stage_milestones,

        # Payment
        "payment_schedule": payment_schedule,

        "project_value": project_value,

        "project_profit": project_profit,

        "total_payment_amount": total_payment_amount,

        "total_paid": total_paid,

        "paid_amount": paid_amount,

        "pending_amount": pending_amount,

        "payment_received_percentage": (
            payment_received_percentage
        ),

        "pending_payment_count": (
            pending_payment_count
        ),

        "balance_amount": balance_amount,

    }

    return render(
        request,
        "owner/project_update.html",
        context
    )


@login_required(login_url='login')
@never_cache
def owner_team(request):
    profile = request.user.userprofile

    if not profile.is_owneruser:
        return redirect('login')

    team_members = UserProfile.objects.filter(
        is_manageruser=True
    ) | UserProfile.objects.filter(
        is_sitemanageruser=True
    )

    team_members = team_members.select_related('user').order_by('user__username')

    return render(request, 'owner/team.html', {
        'team_members': team_members,
        'total_members': team_members.count(),
        'manager_count': team_members.filter(is_manageruser=True).count(),
        'sitepm_count': team_members.filter(is_sitemanageruser=True).count(),
    })

@login_required
def manager_dashboard(request):
    if not request.user.userprofile.is_manageruser:
        return redirect("login")

    return render(request, "manager/dashboard.html")


@login_required
def sitepm_dashboard(request):
    if not request.user.userprofile.is_sitemanageruser:
        return redirect("login")
    print("Its Working")
    return render(request, "sitepm/dashboard.html")


@transaction.atomic
def client_booking(request):

    if request.method == "POST":

        client_name = request.POST.get("client_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        location = request.POST.get("location", "").strip()
        project_type = request.POST.get("project_type", "").strip()

        errors = []

        if not client_name:
            errors.append("Please enter your name.")

        if not phone:
            errors.append("Please enter your phone number.")

        if not location:
            errors.append("Please enter your project location.")

        if not project_type:
            errors.append("Please select your project type.")

        try:
            area = request.POST.get("area_sqft", "").strip()
            area_sqft = Decimal(area) if area else None

            if area_sqft is not None and area_sqft <= 0:
                errors.append("Area must be greater than zero.")

        except InvalidOperation:
            area_sqft = None
            errors.append("Please enter a valid area.")

        try:
            bedroom_count = int(request.POST.get("bedroom_count") or 0)
            living_count = int(request.POST.get("living_room_count") or 0)
            kitchen_count = int(request.POST.get("kitchen_count") or 0)
            bathroom_count = int(request.POST.get("bathroom_count") or 0)

            if min(bedroom_count, living_count, kitchen_count, bathroom_count) < 0:
                errors.append("Room counts cannot be negative.")

        except ValueError:
            bedroom_count = living_count = kitchen_count = bathroom_count = 0
            errors.append("Please enter valid room counts.")

        if errors:
            return render(request, "booking/client_booking.html", {
                "form_errors": errors
            })

        # Existing client phone number irundha reuse pannuvom
        client = Client.objects.filter(phone=phone).first()

        if client:
            client.client_name = client_name
            if email:
                client.email = email
            client.save()
        else:
            client = Client.objects.create(
                client_name=client_name,
                phone=phone,
                email=email or None
            )

        # Unique project code generate pannuvom
        last_project = Project.objects.filter(
            project_code__startswith="IBK-"
        ).order_by("-project_id").first()

        if last_project:
            last_number = int(last_project.project_code.split("-")[1])
            next_number = max(last_number + 1, 9)
        else:
            next_number = 9

        project_code = f"IBK-{next_number:04d}"

        project = Project.objects.create(
            project_code=project_code,
            client=client,
            location=location,
            google_map_link=request.POST.get("google_map_link", "").strip(),
            project_type=project_type,
            area_sqft=area_sqft,
            bedroom_count=bedroom_count,
            living_room_count=living_count,
            kitchen_count=kitchen_count,
            bathroom_count=bathroom_count,
            current_status="enquiry"
        )

        # Extra booking information save pannuvom
        ProjectDetail.objects.create(
            project=project,
            detail_type="enquiry",
            detail_data={
                "property_type": request.POST.get("property_type", ""),
                "budget": request.POST.get("budget", ""),
                "message": request.POST.get("message", ""),
                "source": "public_website"
            }
        )

        messages.success(
            request,
            "Your enquiry has been submitted successfully! "
            "Our team will contact you soon."
        )

        return redirect("client_booking")

    return render(request, "booking/client_booking.html")



@login_required
def client_dashboard(request):

    # =========================================
    # 1. CLIENT PROFILE VALIDATION
    # =========================================

    profile = getattr(request.user, "userprofile", None)

    if not profile or not profile.is_clientuser:
        return redirect("login")

    # =========================================
    # 2. GET CLIENT PROJECTS
    # =========================================

    projects = (
        Project.objects
        .filter(client__user=request.user)
        .select_related("client")
        .order_by("-created_at")
    )

    project = projects.first()

    # =========================================
    # 3. INITIAL VALUES
    # =========================================

    progress = 0

    project_rooms_data = []

    total_rooms = 0
    total_works = 0

    completed_works = 0
    in_progress_works = 0
    pending_works = 0

    execution_progress = 0

    stage_milestones = []
    execution_updates = []

    # =========================================
    # 4. PROJECT PROGRESS
    # =========================================

    progress_map = {
        "enquiry": 1,
        "quotation": 8,
        "site_visit": 25,
        "payment": 50,
        "3d_design": 63,
        "material_selection": 75,
        "execution": 90,
        "handover": 100,
    }

    if project:

        progress = progress_map.get(
            project.current_status,
            0
        )

        # =====================================
        # 5. ROOM-WISE EXECUTION DATA
        # =====================================

        rooms = (
            ProjectRoom.objects
            .filter(project=project)
            .prefetch_related("works")
            .order_by("room_id")
        )

        for room in rooms:

            room_works_data = []

            for work in room.works.all():

                work_status = (
                    work.status or ""
                ).strip().lower()

                area = (
                    Decimal(str(work.area_sqft))
                    if work.area_sqft is not None
                    else Decimal("0")
                )

                rate = (
                    Decimal(str(work.rate_per_sqft))
                    if work.rate_per_sqft is not None
                    else Decimal("0")
                )

                total_amount = (
                    area * rate
                ).quantize(Decimal("1"))

                work_data = {

                    "work_id": work.work_id,

                    "work_name": work.work_name,

                    "work_name_display": (
                        (work.work_name or "")
                        .replace("_", " ")
                        .title()
                    ),

                    "work_description": (
                        work.work_description or ""
                    ),

                    "height": (
                        str(work.height)
                        if work.height is not None
                        else "0"
                    ),

                    "width": (
                        str(work.width)
                        if work.width is not None
                        else "0"
                    ),

                    "area_sqft": str(area),

                    "rate_per_sqft": str(rate),

                    "total_amount": str(total_amount),

                    "status": work_status,

                    "start_date": work.start_date,

                    "completed_date": work.completed_date,

                    "remarks": work.remarks or "",

                }

                room_works_data.append(work_data)

                # =================================
                # WORK STATUS COUNTS
                # =================================

                if work_status == "completed":

                    completed_works += 1

                elif work_status == "in_progress":

                    in_progress_works += 1

                else:

                    pending_works += 1

            # =====================================
            # ROOM PROGRESS
            # =====================================

            room_total_works = len(room_works_data)

            room_completed_works = sum(
                1
                for work in room_works_data
                if work["status"] == "completed"
            )

            room_progress = (
                round(
                    room_completed_works
                    / room_total_works
                    * 100
                )
                if room_total_works
                else 0
            )

            project_rooms_data.append({

                "room_id": room.room_id,

                "room_name": room.room_name,

                "room_type": room.room_type,

                "area_sqft": (
                    str(room.area_sqft)
                    if room.area_sqft is not None
                    else "0"
                ),

                "floor": room.floor,

                "description": room.description or "",

                "works_count": room_total_works,

                "completed_works": room_completed_works,

                "progress_percentage": room_progress,

                "works": room_works_data,

            })

        # =====================================
        # TOTAL EXECUTION STATISTICS
        # =====================================

        total_rooms = len(project_rooms_data)

        total_works = sum(
            room["works_count"]
            for room in project_rooms_data
        )

        execution_progress = (
            round(
                completed_works
                / total_works
                * 100
            )
            if total_works
            else 0
        )

    # =========================================
    # 6. PROJECT STAGE HISTORY
    # =========================================

    if project:

        stage_history = list(
            project.stage_history.order_by("changed_at")
        )

        stage_date_map = {}

        for history in stage_history:

            stage_date_map[history.stage] = history.changed_at

        for stage_value, stage_label in Project.PROJECT_STATUS:

            if stage_value == "enquiry":

                changed_at = project.created_at

            else:

                changed_at = stage_date_map.get(stage_value)

            stage_milestones.append({

                "stage": stage_value,

                "label": stage_label,

                "changed_at": changed_at,

                "is_current": (
                    stage_value == project.current_status
                ),

                "is_completed": (
                    changed_at is not None
                    and stage_value != project.current_status
                ),

            })

    # =========================================
    # 7. PAYMENT DETAILS
    # =========================================

    payment_schedule = []

    project_value = Decimal("0")
    project_profit = Decimal("0")

    total_paid = Decimal("0")
    total_payment_amount = Decimal("0")

    pending_amount = Decimal("0")
    payment_received_percentage = Decimal("0")

    pending_payment_count = 0

    paid_amount = Decimal("0")
    balance_amount = Decimal("0")

    if project:

        payment_schedule = list(
            ProjectPayment.objects
            .filter(project=project)
            .order_by("payment_id")
        )

        project_value = (
            getattr(
                project,
                "project_value",
                Decimal("0")
            ) or Decimal("0")
        )

        project_profit = (
            getattr(
                project,
                "project_profit",
                Decimal("0")
            ) or Decimal("0")
        )

        # =====================================
        # TOTAL PAID AMOUNT
        # =====================================

        total_paid = sum(

            (
                payment.paid_amount

                if (
                    payment.paid_amount is not None
                    and payment.paid_amount > 0
                )

                else (

                    payment.amount

                    if (
                        (payment.status or "").strip().lower()
                        == "paid"
                    )

                    else Decimal("0")

                )

            )

            for payment in payment_schedule

        )

        # =====================================
        # TOTAL PAYMENT AMOUNT
        # =====================================

        total_payment_amount = sum(

            (
                payment.amount
                if payment.amount is not None
                else Decimal("0")
            )

            for payment in payment_schedule

        )

        pending_amount = max(
            total_payment_amount - total_paid,
            Decimal("0")
        )

        # =====================================
        # PAYMENT RECEIVED PERCENTAGE
        # =====================================

        payment_received_percentage = (

            min(
                (
                    total_paid
                    / project_value
                    * Decimal("100")
                ),
                Decimal("100")
            )

            if project_value and project_value > 0

            else Decimal("0")

        )

        # =====================================
        # PENDING INSTALLMENTS
        # =====================================

        pending_payment_count = sum(

            1

            for payment in payment_schedule

            if (
                (payment.status or "").strip().lower()
                != "paid"
            )

        )

        paid_amount = total_paid

        balance_amount = max(
            project_value - paid_amount,
            Decimal("0")
        )

    # =========================================
    # 8. RECENT EXECUTION UPDATES
    # =========================================

    for room in project_rooms_data:

        for work in room["works"]:

            if work["remarks"]:

                update_date = (
                    work["completed_date"]
                    or work["start_date"]
                )

                execution_updates.append({

                    "room_name": room["room_name"],

                    "work_name": work["work_name"],

                    "work_name_display": work["work_name_display"],

                    "status": work["status"],

                    "remarks": work["remarks"],

                    "start_date": work["start_date"],

                    "completed_date": work["completed_date"],

                    "update_date": update_date,

                })

    # Latest dates first
    execution_updates.sort(
        key=lambda item: item["update_date"] or "",
        reverse=True
    )

    execution_updates = execution_updates[:4]

    # =========================================
    # 9. CLIENT DETAILS
    # =========================================

    client = getattr(
        request.user,
        "client_account",
        None
    )

    # =========================================
    # 10. TEMPLATE CONTEXT
    # =========================================

    context = {

        # Project
        "projects": projects,

        "project": project,

        "status_choices": Project.PROJECT_STATUS,

        "progress": progress,

        "client": client,

        # Rooms and Works
        "project_rooms_data": project_rooms_data,

        "total_rooms": total_rooms,

        "total_works": total_works,

        # Execution Statistics
        "execution_progress": execution_progress,

        "completed_works": completed_works,

        "in_progress_works": in_progress_works,

        "pending_works": pending_works,

        "execution_updates": execution_updates,

        # Project Timeline
        "stage_milestones": stage_milestones,

        # Payment
        "payment_schedule": payment_schedule,

        "project_value": project_value,

        "project_profit": project_profit,

        "total_paid": total_paid,

        "paid_amount": paid_amount,

        "total_payment_amount": total_payment_amount,

        "pending_amount": pending_amount,

        "payment_received_percentage": payment_received_percentage,

        "pending_payment_count": pending_payment_count,

        "balance_amount": balance_amount,

    }

    # =========================================
    # 11. RENDER DASHBOARD
    # =========================================

    return render(
        request,
        "client/client_dashboard.html",
        context
    )
