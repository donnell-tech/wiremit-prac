FROM python:3.12-slim

# The folder inside the image where the code lives. Later paths are relative to it.
WORKDIR /code

# Install the dependencies before copying the code. Docker caches each step, so
# changing the code reruns only the steps from "COPY app" down, not this install.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as an ordinary user, not root. The code stays owned by root, so the
# running app can read it but can't change it. gunicorn keeps a small control
# socket in the user's home folder, so the user needs one.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# 0.0.0.0 listens on every network interface in the container. gunicorn's default,
# 127.0.0.1, would accept connections only from inside the container itself.
# "app:create_app()" means: import the package `app` and call create_app().
# The DB_* settings come from the environment, which docker-compose.yml sets.
CMD ["gunicorn", "-b", "0.0.0.0:8000", "app:create_app()"]
