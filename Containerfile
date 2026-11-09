FROM python:3.14.10-slim-trixie@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f

# Keep Debian signature verification; only disable expired snapshot freshness.
RUN rm -f /etc/apt/sources.list.d/* \
    && printf '%s\n' \
      'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/20261108T000000Z/ trixie main' \
      'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian-security/20261108T000000Z/ trixie-security main' \
      > /etc/apt/sources.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.lock /opt/mustertrol/requirements.lock
RUN python -m venv /opt/tools \
    && /opt/tools/bin/pip install --disable-pip-version-check --no-cache-dir \
      --require-hashes --no-deps --only-binary=:all: -r /opt/mustertrol/requirements.lock \
    && /opt/tools/bin/pip check \
    && /opt/tools/bin/pip freeze --all > /opt/mustertrol/python-packages.txt \
    && dpkg-query -W > /opt/mustertrol/debian-packages.txt \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin builder

ENV PATH="/opt/tools/bin:$PATH" HOME=/tmp/home PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
WORKDIR /target
ENTRYPOINT ["copier"]
