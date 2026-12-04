FROM python:3.12.3-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Default: run all three scenarios end-to-end (~3 s). Exit code 1 if any compliance breach.
CMD ["python", "-m", "src.main"]
