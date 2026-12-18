FROM python:3.11-slim
RUN pip install --no-cache-dir confluent-kafka==2.5.3 pyarrow==17.0.0
WORKDIR /app
COPY producer.py live_producer.py ./
CMD ["python", "producer.py", "--help"]
