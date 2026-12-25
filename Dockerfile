# The hosted version. It has no local model, so names are found by plain code.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY reqbreak reqbreak
COPY samples samples
ENV REQBREAK_NO_MODEL=1 REQBREAK_MAX_MB=20 PORT=8080
RUN useradd --no-create-home runner
USER runner
EXPOSE 8080
CMD ["python", "app.py", "--host", "0.0.0.0"]
