from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.contrib.auth.decorators import login_required

# Create your views here.
@never_cache
def home(request):
    return render(request, 'home/home.html')

@login_required
@never_cache
def dashboard(request):
    return render(request, 'home/dashboard.html')