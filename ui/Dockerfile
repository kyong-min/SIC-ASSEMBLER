FROM sic-assembler:ubuntu24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY Makefile ./
COPY src ./src
RUN make CC=gcc bonus
COPY samples ./samples
COPY tests ./tests
COPY ui/server.py ui/cli_adapter.py ./ui/
COPY ui/static ./ui/static
COPY ui/tests/test_app.py ./ui/tests/
RUN mkdir -p /app/ui/runs
EXPOSE 8000
CMD ["python3", "ui/server.py", "--host", "0.0.0.0", "--port", "8000"]
