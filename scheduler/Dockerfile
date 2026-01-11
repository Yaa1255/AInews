FROM alpine:3.20

# 需要：cron（busybox 自带 crond）、curl、时区数据
RUN apk add --no-cache ca-certificates curl tzdata busybox-suid

WORKDIR /app

# crontab 放到 Alpine 约定位置
COPY crontab /etc/crontabs/root

# 入口脚本（启动 crond -f）
COPY entrypoint.sh /entrypoint.sh

# 处理 Windows CRLF，避免 /bin/sh\r 之类问题；并赋可执行权限
RUN sed -i 's/\r$//' /entrypoint.sh /etc/crontabs/root \
 && chmod +x /entrypoint.sh

# 用 sh 执行，避免直接 exec 脚本时受换行/解释器影响
CMD ["sh", "/entrypoint.sh"]
