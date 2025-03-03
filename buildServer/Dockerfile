FROM docker:dind

# Install git using apk
RUN apk add --no-cache git python3 py3-pip py3-dotenv

WORKDIR /app
COPY main.py .

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
CMD ["/entrypoint.sh"]
