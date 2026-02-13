from django.shortcuts import render
from django.views.decorators.cache import never_cache


def home_page(request):
    return render(request, 'home.html')

def deploy_page(request):
    return render(request, 'Deployments.html')

def new_deploy(request):
    return render(request,'new_deploy.html')