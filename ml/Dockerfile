FROM python:3.11-slim
WORKDIR /app
# Một image dùng cho cả 3 việc: máy chủ MLflow, huấn luyện (train.py) và phục vụ mô hình (mlflow models serve)
RUN pip install --no-cache-dir \
    mlflow==2.17.2 scikit-learn==1.5.2 pandas==2.2.3 duckdb==1.1.3 "numpy<2" \
    "sqlalchemy==2.0.36" "alembic==1.14.0" boto3 psycopg2-binary "tzdata==2024.2"
COPY . .
