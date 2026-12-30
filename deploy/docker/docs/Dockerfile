FROM node:24-bookworm-slim AS likec4
RUN npm install -g --no-audit --no-fund likec4@1.62.0

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY --from=likec4 /usr/local/bin/node /usr/local/bin/node
COPY --from=likec4 /usr/local/lib/node_modules/likec4 /usr/local/lib/node_modules/likec4
RUN ln -s /usr/local/lib/node_modules/likec4/bin/likec4.mjs /usr/local/bin/likec4

WORKDIR /workspace

COPY requirements-docs.txt /tmp/requirements-docs.txt
RUN pip install --no-cache-dir -r /tmp/requirements-docs.txt \
    && rm -f /tmp/requirements-docs.txt

COPY deploy/docker/docs/entrypoint.sh /usr/local/bin/docs-entrypoint
RUN chmod +x /usr/local/bin/docs-entrypoint

EXPOSE 8017

ENTRYPOINT ["docs-entrypoint"]
CMD ["serve", "--dev-addr", "0.0.0.0:8017"]
