from django.shortcuts import render
from django.http import JsonResponse ,HttpResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
import requests
import json
import docker
import os
from .models import CustomUser,DEPLOYMENTS
from django.shortcuts import render, redirect
from .forms import CustomUserCreationForm
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm

@csrf_exempt
def run(request):
    if request.method == "POST":
        try:
            # Parse the JSON request body
            body = json.loads(request.body)
            github_url = body.get("githubUrl", None)
            docker_user = os.getenv("DOCKER_USERNAME")
            docker_pass = os.getenv("DOCKER_PASSWORD")
            image_name = os.getenv("IMAGE_NAME")
            cmd = os.getenv("CMD")
            env_content = os.getenv("ENV_CONTENT", "")
            name=body.get('name')
            user_uid = body.get('user_id')

            # Validate required parameters
            if not all([github_url, docker_user, docker_pass, image_name,name,user_uid]):
                return JsonResponse({
                    "status": "error",
                    "message": "Missing required parameters (githubUrl, dockerUser, dockerPass, imageName, name, user_id)."
                })

            try:
                user = CustomUser.objects.get(uid=user_uid)
            except CustomUser.DoesNotExist:
                return JsonResponse({'error': 'User not found'}, status=404)
            

            # Environment variables
            env_vars = {
                "GIT_URL": github_url,
                "DOCKER_USERNAME": docker_user,
                "DOCKER_PASSWORD": docker_pass,
                "IMAGE_NAME": image_name,
                "CMD":cmd,
                "ENV_CONTENT": env_content
            }
            # Docker volume bindings
            repo_name = github_url.split("/")[-1].replace(".git", "")
            

            # Initialize Docker client
            client = docker.from_env()

            # Run the container
            
           # docker run   -e GIT_URL=https://github.com/Sahiiil1406/ServerHealthChecker.git   -e DOCKER_USERNAME=sahil1406   -e DOCKER_PASSWORD=dckr_pat_xtvZyHE9hxT7nYSXW0cPACJlibc   -e IMAGE_NAME=serverhealthchecker   -v /var/run/docker.sock:/var/run/docker.sock   --privileged   final
            # os.system(f"docker run -d -e GIT_URL={github_url} -e DOCKER_USERNAME={docker_user} -e DOCKER_PASSWORD={docker_pass} -e IMAGE_NAME={image_name} -v /var/run/docker.sock:/var/run/docker.sock --privileged final")
            #get logs

            container = client.containers.run(
                    image="final_deploy",  # Replace 'final' with your image name
                    detach=True,
                    environment=env_vars,
                    volumes={
                        "/var/run/docker.sock": {"bind": "/var/run/docker.sock", "mode": "rw"}
                    },
                    privileged=True
                )

            logs = container.logs(stream=True)
            logs_output = ""
            for log in logs:
               logs_output += log.decode('utf-8')

            # Stop and remove the container and remove image
            
            container.stop()     
            container.remove() 

            #hit a URL to show success:url:http://172.25.96.1:8001/api/webhook ,request type:POST,req.body:{id,image_name,image_port}
            payload = {
                "id": container.id,
                "image_name": image_name,
                "image_port": "3000"
            }
            
            try:
                webhook_url = "http://localhost:8001/api/webhook/"
                response = requests.post(webhook_url, json=payload)
                print(response.json())
            except Exception as e:
                print(f"Failed to hit webhook URL: {str(e)}")
            
            deployment = DEPLOYMENTS.objects.create(name=name, gitURL=github_url, status='READY', user=user)


            return JsonResponse({
                "status": "success",
                "message": "Container executed successfully.",
                "containerId": container.id,
                "containerLogs": logs_output.strip()
            })

        except Exception as e:
            return JsonResponse({
                "status": "error",
                "message": "Failed to execute container.",
                "error": str(e),
            })

    return JsonResponse({
        "status": "error",
        "message": "Invalid request method. Use POST."
    })

def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = CustomUserCreationForm()
    return render(request, 'register.html', {'form': form})

def login_user(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})

def logout_user(request):
    logout(request)
    return redirect('login')

def GetMyDeploys(request):
    if request.method == 'GET':
        user_id = request.GET.get('user_id')
        if not user_id:
            return JsonResponse({"error": "User ID is required"}, status=400)

        try:
            deploy_data = DEPLOYMENTS.objects.filter(user__uid=user_id, status="READY")
            if not deploy_data.exists():
                return JsonResponse({"message": "No Deployed Projects Found"}, status=404)

            deployments = [
                {
                    "name": deployment.name,
                    "gitURL": deployment.gitURL,
                    "status": deployment.status,
                    "user": deployment.user.uid
                }
                for deployment in deploy_data
            ]

            return JsonResponse(deployments, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)