FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "psycopg[binary]==3.2.9" confluent-kafka==2.8.2 redis==5.2.1 neo4j==5.28.1 minio==7.2.15
COPY *.py ./
ENV PYTHONUNBUFFERED=1
CMD ["python","bridge.py"]
