FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY dp360_scanner ./dp360_scanner
RUN pip install --no-cache-dir .

ENTRYPOINT ["dp360-scan"]
CMD ["--help"]
