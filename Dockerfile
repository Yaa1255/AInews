FROM python:3.10-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV TZ=Asia/Tokyo

# 系统依赖（trafilatura/lxml 相关更稳）
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# 拷贝代码
COPY . /app

EXPOSE 8000

# 强制：没有 Key 就直接退出（满足你“必须要 key 才能跑”）
CMD ["bash", "-lc", "test -n \"$DEEPSEEK_API_KEY\" || (echo \"ERROR: DEEPSEEK_API_KEY is required\" && exit 1); uvicorn app.main:app --host 0.0.0.0 --port 8000"]
