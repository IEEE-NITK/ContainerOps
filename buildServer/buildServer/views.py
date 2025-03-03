from django.shortcuts import render
from django.views.decorators.cache import never_cache


def start(request):
    return render(request, 'start.html')

def logs_view(request):
    return render(request, "logs.html")