FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base
ENV TZ=UTC LC_ALL=C.UTF-8 LANG=C.UTF-8 PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update -qq && apt-get install -y --no-install-recommends make=4.3-4.1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app

FROM base AS grader
COPY grader.lock /opt/grader.lock
RUN python -m pip install --disable-pip-version-check --no-cache-dir --require-hashes -r /opt/grader.lock \
 && mkdir -m 700 /grade && mkdir /grade/tests
WORKDIR /grade

FROM base AS agent
COPY --chown=10001:10001 app/ /app/
RUN chown 10001:10001 /app && cp -R /app /seed
USER 10001:10001
CMD ["sh"]
