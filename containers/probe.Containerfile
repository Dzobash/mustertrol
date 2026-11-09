FROM docker.io/library/debian@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2
ARG EXPECTED_SCOPE
COPY probe.sh /probe.sh
RUN /bin/sh /probe.sh
RUN /bin/sh /probe.sh
