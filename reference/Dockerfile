# The reference host's container. It is built with the repository's root as its context,
# because the host reads spec/ and values/ beside reference/:
#
#     docker build -f reference/Dockerfile -t values-host .
#
# OPERATING.md says how it is run.
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.12 /uv /usr/local/bin/uv

# The image's own Python is used, the installed files are compiled once, and nothing is linked
# to a cache that is not in the image.
ENV UV_PYTHON=/usr/local/bin/python3 UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# spec/, values/ and reference/ keep their places relative to one another. The checker and the
# host are installed editable, where they lie: the checker finds spec/prompts and spec/schema
# beside itself, and the host finds values/. Only what the service reads is copied, so nothing
# a checkout holds of its own, such as an environment or the day's totals, reaches the image.
WORKDIR /srv
COPY spec/checker/pyproject.toml spec/checker/
COPY spec/checker/values_checker spec/checker/values_checker
COPY spec/prompts spec/prompts
COPY spec/schema spec/schema
COPY values values
COPY reference/pyproject.toml reference/uv.lock reference/start.sh reference/
COPY reference/values_host reference/values_host
RUN uv sync --project reference --locked --no-dev

# The service runs as this user, which owns nothing but the data directory.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin values \
    && mkdir /data \
    && chown values:values /data

ENV PATH=/srv/reference/.venv/bin:$PATH HOST=0.0.0.0 DATA_DIRECTORY=/data
EXPOSE 8000
CMD ["sh", "/srv/reference/start.sh"]
