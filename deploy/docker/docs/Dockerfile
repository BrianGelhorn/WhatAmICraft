FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

COPY requirements-docs.txt /tmp/requirements-docs.txt
RUN pip install --no-cache-dir -r /tmp/requirements-docs.txt \
    && rm -f /tmp/requirements-docs.txt

COPY deploy/docker/docs/entrypoint.sh /usr/local/bin/docs-entrypoint
RUN chmod +x /usr/local/bin/docs-entrypoint

EXPOSE 8017

ENTRYPOINT ["docs-entrypoint"]
CMD ["serve", "--dev-addr", "0.0.0.0:8017"]
