FROM python:3.11-slim
WORKDIR /workshop
COPY src src
COPY fixtures fixtures
ENV PYTHONPATH=/workshop/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 19320
CMD ["python", "-m", "prismbench", "--db", "/state/kits.sqlite", "serve", "--host", "0.0.0.0", "--port", "19320"]
