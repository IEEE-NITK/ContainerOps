from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

class CustomUserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        if not username:
            raise ValueError("Users must have a username")

        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username,email,password=None, **extra_fields):
        """Creates and saves a superuser with all admin privileges."""
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_staff", True)  
        return self.create_user(username=username, email=email, password=password, **extra_fields) 
    
class User(AbstractBaseUser):

    email = models.EmailField(unique=True, blank=False)
    username = models.CharField(unique=True, max_length=150, blank=False)
    is_staff = models.BooleanField(default=False)
    is_superuser=models.BooleanField(default=False)
    uid = models.AutoField(primary_key=True)
    objects = CustomUserManager()

    USERNAME_FIELD = 'username'

    class Meta:
        ordering = ['username']

    def __str__(self):
        return self.username


class Deployments(models.Model):
    class StatusChoices(models.TextChoices):
        READY = "ready"
        BUILDING = "building"
        FAILED = "failed"
        DEPLOYED = "deployed"
    
    name= models.CharField(blank=True, max_length=200)
    username = models.CharField(max_length=200)
    git_url = models.URLField(blank=False)
    branch= models.CharField(max_length=100, default='main')
    deployed_domain = models.URLField(blank=True, null=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    container_id = models.CharField(blank=True,null=False)
    port= models.CharField(blank=True, null=False)
    status = models.CharField(
        max_length=20,
        choices = StatusChoices.choices,
        default=StatusChoices.BUILDING
    )

    user = models.ForeignKey(User, to_field='username',on_delete=models.CASCADE)
    
    def __str__(self):
        deployment_details=[
            f"Deployment by {self.user.username} | "
            f"GIT_URL: {self.git_url} | "
            f"Branch: {self.branch} | "
            f"Status: {self.status} | "   
        ]

        if(self.status=="deployed"):
            deployment_details.append(f"Domain: {self.deployed_domain} |")

        return deployment_details

