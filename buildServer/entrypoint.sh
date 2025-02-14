#!/bin/sh
set -e 

echo "Cloning repo: $GIT_URL"
git clone "$GIT_URL"

REPO_NAME=$(basename "$GIT_URL" .git)
cd "$REPO_NAME"

echo "Running Python script..."
python3 ../main.py

echo "Building Docker image: $IMAGE_NAME"
docker build -t "$IMAGE_NAME" .

echo "Logging in to Docker Hub..."
echo "$DOCKER_PASSWORD" | docker login -u "$DOCKER_USERNAME" --password-stdin

echo "Tagging image..."
docker tag "$IMAGE_NAME" "$DOCKER_USERNAME/$IMAGE_NAME"

echo "Pushing image to Docker Hub..."
docker push "$DOCKER_USERNAME/$IMAGE_NAME"
