FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SIM_BUFFER_PATH=/var/lib/motionnode-sim/sim_queue.sqlite3

WORKDIR /app

COPY pyproject.toml README.md ./
COPY motionnode_simulator ./motionnode_simulator

RUN pip install --no-cache-dir --no-deps . \
    && useradd --create-home --shell /bin/sh simuser \
    && mkdir -p /var/lib/motionnode-sim \
    && chown -R simuser:simuser /app /var/lib/motionnode-sim

USER simuser

VOLUME ["/var/lib/motionnode-sim"]

ENTRYPOINT ["motionnode-sim"]
