FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir -e .

COPY relbot/ relbot/
COPY config/ config/

ENV RELBOT_GITHUB_TOKEN=""
ENV RELBOT_WEBHOOK_SECRET=""

EXPOSE 8080

ENTRYPOINT ["relbot"]
CMD ["serve", "--config", "config/relbot.yaml"]
