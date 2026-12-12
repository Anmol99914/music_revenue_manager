from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.contrib.auth.decorators import login_required

from .content import FEATURES, STEPS


@never_cache
def home(request):
    if request.user.is_authenticated:
        return redirect("workspace_list")
    return render(request, "home/home.html", {"features": FEATURES, "steps": STEPS})

"""
@login_required
@never_cache
def dashboard(request):
    return render(request, "home/dashboard.html")
"""