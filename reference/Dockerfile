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

# spec/, values/ and reference/ are carried whole, in the same places relative to one another,
# so the standard, the packages and the host are always those of one commit. The checker and
# the host are installed editable, where they lie: the checker finds spec/prompts and
# spec/schema beside itself, and the host finds values/. Dockerfile.dockerignore keeps out what
# a checkout holds of its own, such as an environment or the day's totals.
WORKDIR /srv
COPY spec spec
COPY values values
COPY reference reference
RUN uv sync --project reference --locked --no-dev --no-cache

# The service runs as this user, which owns nothing but the data directory.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin values \
    && mkdir /data \
    && chown values:values /data

ENV PATH=/srv/reference/.venv/bin:$PATH HOST=0.0.0.0 DATA_DIRECTORY=/data
EXPOSE 8000
CMD ["sh", "/srv/reference/start.sh"]
