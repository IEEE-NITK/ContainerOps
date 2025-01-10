from django.contrib import admin
from django.urls import path
from . import views


urlpatterns = [
    path('run/',views.run,name="run"),
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('MyDeploy/', views.GetMyDeploys, name='Mydeploys'),
]
