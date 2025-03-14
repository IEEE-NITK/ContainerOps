import requests
import json
from django.utils import timezone
import docker
import os
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from .forms import SignupForm
from .models import User, Deployments
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import requests
from django.shortcuts import render, redirect
from social_django.models import UserSocialAuth
from .decorators import github_login_required

import requests
from django.shortcuts import render, redirect
from social_django.models import UserSocialAuth

@github_login_required
def fetch_repos(request):
    try:
        social = UserSocialAuth.objects.get(user=request.user, provider='github')
        access_token = social.extra_data.get('access_token')

        if not access_token:
            return redirect('social:begin', backend='github') 

        headers = {'Authorization': f'token {access_token}'}
        response = requests.get('https://api.github.com/user/repos', headers=headers)

        if response.status_code == 200:
            repos = response.json()
            return render(request, 'repos.html', {'repos': repos})

        elif response.status_code == 401:
            return redirect('social:begin', backend='github')

        else:
            error = response.json()
            return render(request, 'error.html', {'error': error})

    except UserSocialAuth.DoesNotExist:
        return redirect('social:begin', backend='github')

def login_user(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('api:home')
        
        else:
            username = request.POST.get('username')
            if not User.objects.filter(username=username).exists():
                # Redirect to signup page
                return redirect('api:signup')  
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def create_user(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            form.save()
            
            # redirect to login page
            # request.session['signup_success'] = True
            return redirect('api:login')

    
    else:
        form = SignupForm()

    return render(request, 'signup.html', {'form': form})


@login_required
def home(request):
    return render(request, 'home.html')

@github_login_required
def new_project(request):
    git_url = request.GET.get('git_url') 
    return render(request, 'deploy_info.html', {'git_url': git_url})

@login_required
def logout_user(request):
    logout(request)
    return redirect('/')

@login_required
def list_deployments(request):
    deployments = Deployments.objects.all()
    return render(request, 'deployments.html', {'deployments': deployments})

@github_login_required
def run(request):
    if request.method == "POST":
     
        try:
            # if request.content_type == "application/json":
            #     body = json.loads(request.body)
            #     github_url = body.get("github_url")
            #     user_uid = body.get("user_id")
            #     work=body.get("work")#work=deploy/redeploy

            github_url = request.POST.get("github_url")
            cmd = request.POST.get("cmd")
            work=request.POST.get("work")
            proj_name = request.POST.get("Name")

            user = request.user
            username = user.username
            # user_uid = user.uid
            print(github_url, cmd)
            docker_host = os.getenv("DOCKER_HOST")
            docker_user = os.getenv("DOCKER_USERNAME")
            docker_pass = os.getenv("DOCKER_PASSWORD")
            image_name = os.getenv("IMAGE_NAME")
            
            # cmd = os.getenv("CMD")
            #env_content = os.getenv("ENV_CONTENT", "")
            env_content="PORT=3000"
            # github_url="https://github.com/Sahiiil1406/test-cops"
            # print(image_name)
          
            # Validate required parameters
            if not all([github_url, docker_user, docker_pass, image_name]):
                return JsonResponse({"status": "error", "message": "Missing required parameters."})
            
            deployment = Deployments.objects.create(
        
                name=proj_name,
                username=username,
                git_url=github_url,
                branch="main",  
                status=Deployments.StatusChoices.BUILDING,
                user=user,
                cmd=cmd,
                
            )
      
            # try:
            #     user = User.objects.get(uid=user_uid)
            # except User.DoesNotExist:
            #     return JsonResponse({'error': 'User not found'}, status=404)
       
            # Clone repository, build, and push image
            try:
                client = docker.from_env()
                print(f"Docker client initialized: {client}")
            except docker.errors.DockerException as e:
                  
                deployment.status = Deployments.StatusChoices.FAILED
                deployment.save()
                print(f"Error initializing Docker client: {str(e)}")
                return JsonResponse({"status": "error", "message": f"Docker client error: {str(e)}"})
              
            except Exception as e:
                print(f"Unexpected error: {str(e)}")
            # build the image manually using docker build -t final_deploy . (before calling the run fn)

            try:
                container = client.containers.run(
                    image='final_deploy',
                    detach=True,
                    environment={
                        "GIT_URL": github_url,
                        "DOCKER_USERNAME": docker_user,
                        "DOCKER_PASSWORD": docker_pass,
                        "IMAGE_NAME": image_name,
                        "CMD": cmd,
                        "ENV_CONTENT": env_content
                    },
                    volumes={"/var/run/docker.sock": {"bind": "/var/run/docker.sock", "mode": "rw"}},
                    privileged=True,
                )
                print(f"Container started with ID: {container.id}")

            except docker.errors.APIError as e:
                deployment.status = Deployments.StatusChoices.FAILED
                deployment.save()
                return JsonResponse({"status": "error", "message": f"Container error: {str(e)}"})
    
            except docker.errors.ImageNotFound as e:
                print(str(e))
            except Exception as e:
                        print(str(e))

            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                    'run_updates',
                    {
                        'type': 'run_data',  # Matches consumer method
                        'data': "Sending LOGS..."
                    }
                )
            # Stream logs
         
            logs = container.logs(stream=True)
            logs_output = ""
            for log in logs:
                decoded_log = log.decode("utf-8")
                async_to_sync(channel_layer.group_send)(
                    'run_updates',
                    {
                        'type': 'run_data',
                        'data': decoded_log
                    }
                )
                    
            container.stop()
            container.remove()
            #hit a URL to show success:url: http://172.25.96.1:8001/api/webhook request type:POST,req.body:{id,image_name,image_port}
            payload = {
                "id": container.id,
                "image_name": image_name,
                "image_port": "3000",
                "work":work,
            }
            
            try:
                webhook_url = "http://localhost:8001/api/webhook/"
                response = requests.post(webhook_url, json=payload)
                
                webhook_response = response.json()
                final_container_id = webhook_response.get("container_id")

                if final_container_id:
                    deployment.container_id = final_container_id
                    deployment.status = Deployments.StatusChoices.DEPLOYED
                    deployment.save()
                    print(f"{deployment.name} has been successfully deployed! Container id: {final_container_id}")

            except Exception as e:
                print(f"Failed to hit webhook URL: {str(e)}")
            
            return JsonResponse({
                "status": "success",
                "message": "Container executed successfully.",
                "containerId": container.id,
                "logs":logs_output
            })

        except Exception as e:
           return JsonResponse({
                "status": "error",
                "message": "Failed to execute container.",
                "error": str(e),
            })

    return JsonResponse({"status": "error", "message": "Invalid request method. Use POST."})


@github_login_required
def redeploy(request):
    if request.method == "POST":
       
        try:
            deployment_name = request.POST.get("deployment_name")
            container_id = request.POST.get("container_id")
            image_name = os.getenv("IMAGE_NAME")
            print(deployment_name, container_id)
    
            if not all([deployment_name, container_id]):
                return JsonResponse({"status": "error", "message": "Missing required parameters."})

            try:  
                deployment = Deployments.objects.get(name=deployment_name, container_id=container_id)
            except Deployments.DoesNotExist:
                return JsonResponse({"status": "error", "message": "Deployment not found."})

            client = docker.from_env()
   
            container = client.containers.run(
                image=image_name,
                detach=True,
                environment={
                    "GIT_URL": deployment.git_url,
                    "CMD": deployment.cmd,
                },
                volumes={"/var/run/docker.sock": {"bind": "/var/run/docker.sock", "mode": "rw"}},
                privileged=True,
            )

            # Trigger webhook
            payload = {
                "id": container.id,
                "image_name": image_name,
                "image_port": "3000",
                "work": "redeploy",
            }
           
            try:
                webhook_url = "http://localhost:8001/api/webhook/"
                response = requests.post(webhook_url, json=payload)
                
                webhook_response = response.json()
                final_container_id = webhook_response.get("container_id")

                if final_container_id:
                    deployment.container_id = final_container_id
                    deployment.status = Deployments.StatusChoices.DEPLOYED
                    deployment.save()
                    return JsonResponse({
                        "status": "success",
                        "message": "Container redeployed successfully.",
                        "containerId": final_container_id
                    })
        
            except Exception as e:
                return JsonResponse({
                    "status": "error",
                    "message": f"Failed to hit webhook: {str(e)}"
                })

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)})

    return JsonResponse({"status": "error", "message": "Invalid request method. Use POST."})

