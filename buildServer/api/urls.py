from django.contrib import admin
from django.urls import path, include
from . import views

app_name="api"
urlpatterns = [
    
    path('signup/', views.create_user, name="signup"),
    path('login/', views.login_user, name="login"),
    path('logout/', views.logout_user, name="logout"),
    path('home/', views.home, name="home"),
    path('fetch_repos/', views.fetch_repos, name='fetch_repos'),
    path('deploy/', views.run, name='deploy'),
    path('list_deployments/', views.list_deployments, name='list_deployments'),
]
