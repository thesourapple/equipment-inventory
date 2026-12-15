FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py test_inventory.py ./
COPY templates/ templates/
COPY static/ static/
USER 10001
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "app:app"]
