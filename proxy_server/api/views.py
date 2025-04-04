from django.shortcuts import render
import json
from django.http import JsonResponse,HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .store import store
from .store import PORT
import os
import docker

# import threading

# Create your views here.

def update_nginx_config(config_file, base_url, conditions):
    data = [
        "events {",
        "    worker_connections 1024;",
        "}",
        "",
        "http {",
        "   map $subdomain $upstream {"
    ]
    for subdomain, upstream in store.items():
         data.append(f"    {subdomain}   {base_url}:{upstream};")

    # Add the default case
    data.append("    default \"\";")
    data.append("}")
    data.extend([
        "",
        "server {",
        "    listen 8000;",
        f"    server_name ~^(?<subdomain>[^.]+)\\.{base_url};",
        "",
        "    location / {",
        "        if ($upstream = \"\") {",
        "            return 200 \"No such subdomain\";",
        "        }",
        "        proxy_pass $upstream;",
        "    }",
        "}",
        "}",
    ])
    with open(config_file, "w") as file:
        file.write("\n".join(data))

# def run_in_background(data, base_url):
#     global PORT
#     client = docker.from_env()

#     try:
#         if data['work'] == 'redeploy':
            
#             old_id = data['id']
            
#             if old_id in store:
#                 port = store[old_id]


#                 old_container = client.containers.get(old_id)
#                 old_container.stop()
#                 old_container.remove()


#                 new_container = client.containers.run(
#                     data['image_name'], 
#                     detach=True, 
#                     ports={data['image_port']: port}
#                 )


#                 store[new_container.id] = port
#                 print(f"Redeployed {data['image_name']} on port {port}")

#             else:
#                 print("Old container not found in store.")

#         else:
#             new_container = client.containers.run(
#                 data['image_name'],
#                 detach=True,
#                 ports={data['image_port']: PORT}
#             )


#             store[new_container.id] = PORT
#             PORT += 1
#             print(f"Deployed new container on port {PORT - 1}")


#         threading.Thread(
#             target=update_nginx_config, 
#             args=("./test", base_url, store)
#         ).start()

#     except Exception as e:
#         print(f"Error in Docker operation: {str(e)}")


# @csrf_exempt
# def webhook(request):
#     if request.method == 'POST':
#         print("Webhook called")
        
#         try:
#             data = json.loads(request.body)
#             base_url = "http://172.25.96.1"

#             threading.Thread(
#                 target=run_in_background,
#                 args=(data, base_url)
#             ).start()
#             return JsonResponse({"status": "accepted", "message": "Deployment started in the background."}, status=202)

#         except Exception as e:
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)

#     return JsonResponse({"status": "error", "message": "Invalid request method"}, status=400)



# def stop_container(request):
#     if request.method == 'POST':
#         try:
#             data = json.loads(request.body)
#             container_id = data['id']
            
#             def stop_in_background():
#                 client = docker.from_env()
#                 try:
#                     if container_id in store:
#                         # Stop and remove the container
#                         container = client.containers.get(container_id)
#                         container.stop()
#                         container.remove()

#                         # Remove the entry from the store
#                         del store[container_id]

#                         # Update NGINX config in background
#                         threading.Thread(
#                             target=update_nginx_config, 
#                             args=("./test", "http://172.25.96.1", store)
#                         ).start()

#                         print(f"Container {container_id} stopped and removed.")
                    
#                 except Exception as e:
#                     print(f"Error stopping container {container_id}: {str(e)}")

#             # Run in background
#             threading.Thread(target=stop_in_background).start()

#             # Return immediate response
#             return JsonResponse({"status": "accepted", "message": "Container stop initiated."}, status=202)

#         except Exception as e:
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)

#     return JsonResponse({"status": "error", "message": "Invalid request method"}, status=400)


@csrf_exempt
def webhook(request):
    global PORT
    if(request.method=='POST'):
        print("Webhook called")
        data = json.loads(request.body)
        print(data)
        #data have id and image_name and image_port
        #create a new container
        client = docker.from_env()
        if(data['work']=='redeploy'):
            #make db call to get the port of the container in database
            id=data['id']#hit api to get the id of the container
            port=store[data['id']]
            #stop the container
            client.containers.get(id).stop()
            #remove the container
            client.containers.get(id).remove()
            #rerun the container
            new_container = client.containers.run(data['image_name'],detach=True,ports={data['image_port']:port})
            return JsonResponse({"status": "ok", "container_id": new_container.id})
            
        new_container = client.containers.run(data['image_name'],detach=True,ports={data['image_port']:PORT})

        #update the store
        store[data['id']] = PORT
        PORT+=1
        #update the nginx configuration
        update_nginx_config("./test","http://172.25.96.1",store)
        return JsonResponse({"status": "ok", "container_id": new_container.id})

def stop_container(request):
    if(request.method=='POST'):
        data = json.loads(request.body)
        client = docker.from_env()
        id=data['id']#hit api to get the id of the container
        #stop the container
        client.containers.get(id).stop()
        #remove the container
        client.containers.get(id).remove()
        #remove the entry from the store
        del store[id]#delete the entry from the db
        #update the nginx configuration
        update_nginx_config("./test","http://172.25.96.1",store)
        return JsonResponse({"status": "ok"})
