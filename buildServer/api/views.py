import requests
import json
import docker
import os
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from .forms import SignupForm
from .models import User, Deployments
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import sync_to_async, async_to_sync
import requests

from social_django.models import UserSocialAuth
from .decorators import github_login_required

import asyncio
from channels.db import database_sync_to_async
from django.core.exceptions import ObjectDoesNotExist
import httpx
from asgiref.sync import sync_to_async


GITHUB_WEBHOOK_URL = "https://71a5d10bc93409f27fb16e2b912d2ad8.serveo.net/api/github-webhook/"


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

@csrf_exempt
def github_webhook(request):
    if request.method == "POST":
        try:
            print("GitHub Webhook received")
            # print(f"Request headers: {request.headers}")
            # print(f"Request body: {request.body}")

            # Parse the payload
            try:
                payload = json.loads(request.body.decode("utf-8"))
            except json.JSONDecodeError as e:
                return JsonResponse({"error": f"Invalid JSON payload: {str(e)}"}, status=400)

            # Get GitHub event type
            event = request.headers.get("X-GitHub-Event")
            print(f"GitHub Event: {event}")

            if event == "push":
                try:
                    repo_url = payload["repository"]["clone_url"].rstrip(".git")  
                    branch = payload["ref"].split("/")[-1]  # Extract branch name
                except KeyError as e:
                    return JsonResponse({"error": f"Missing expected field: {str(e)}"}, status=400)
                
                print(f"Received push event for {repo_url} on branch {branch}")
                
                # Find matching deployment
                deployments = Deployments.objects.filter(git_url=repo_url, branch=branch).order_by('-id')
                if not deployments:
                    return JsonResponse({"error": "No matching deployment found"}, status=404)

                # Redeploy the application
                deployment = deployments.first()
                redeploy_url = "http://localhost:8000/api/redeploy/"
                redeploy_payload = {
                    "deployment_name": deployment.name,
                    "container_id": deployment.container_id
                }

                response = requests.post(redeploy_url, data=redeploy_payload)
                
                if response.status_code == 200:
                    return JsonResponse({"status": "success", "message": "Redeployment triggered!"})
                else:
                    return JsonResponse({"status": "error", "message": "Redeployment failed!"})

            return JsonResponse({"message": "Event received but not processed"})

        except Exception as e:
            print(f"Error occurred: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request method"}, status=400)

@sync_to_async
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
            user_uid = user.uid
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
            
            #adding webhook for github
            repo_parts = github_url.rstrip("/").split("/")
            if len(repo_parts) < 2:
                return JsonResponse({"status": "error", "message": "Invalid GitHub URL."})
            repo_owner = repo_parts[-2]
            repo_name = repo_parts[-1]

            try:
                social = UserSocialAuth.objects.get(user=request.user, provider='github')
                access_token = social.extra_data.get('access_token')
                if not access_token:
                    print("no token")
                
            except UserSocialAuth.DoesNotExist:
                return JsonResponse({"status": "error", "message": "GitHub authentication required."})
     
            headers = {"Authorization": f"token {access_token}", "Accept": "application/vnd.github.v3+json"}
            webhooks_url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/hooks"
            response = requests.get(webhooks_url, headers=headers)
           
            if response.status_code == 200:
                webhooks = response.json()
                for webhook in webhooks:
                    if webhook["config"]["url"] == GITHUB_WEBHOOK_URL:
                        print("Webhook already exists.")
                        break
            
                else:
                    # Create a new webhook
                    payload = {
                        "name": "web",
                        "active": True,
                        "events": ["push"],  # Trigger on push events
                        "config": {
                            "url": GITHUB_WEBHOOK_URL,
                            "content_type": "json",
                            "insecure_ssl": "0",
                        },
                    }
                    webhook_response = requests.post(webhooks_url, headers=headers, json=payload)
                    if webhook_response.status_code == 201:
                        print("GitHub webhook created successfully.")
                    else:
                        print("Failed to create GitHub webhook:", webhook_response.json())

            else:
                print("Failed to fetch webhooks:", response.json())

            ##
            deployment = Deployments.objects.create(
        
                name=proj_name,
                username=username,
                git_url=github_url,
                branch="main",  
                status=Deployments.StatusChoices.BUILDING,
                user=user,
                cmd=cmd,
                
            )
            print(f"Deployment created in db git=: {github_url}")
      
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


@csrf_exempt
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

