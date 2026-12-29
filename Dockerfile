FROM python:3.13-slim
WORKDIR /app

# Cùng image phục vụ FastAPI và Mock Jira, không cần dependencies UI local.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt \
    && groupadd --gid 10001 delivery \
    && useradd --uid 10001 --gid 10001 --no-create-home delivery \
    && install -d -o delivery -g delivery /app/logs
COPY app ./app
COPY data ./data
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
