FROM signum-sol:local
USER root
RUN apt-get update && apt-get install -y --no-install-recommends xvfb x11vnc novnc websockify \
    && rm -rf /var/lib/apt/lists/*
COPY deploy/visual.sh /usr/local/bin/signum-visual
RUN chmod 755 /usr/local/bin/signum-visual
USER www-data
WORKDIR /opt/signum/web
CMD ["/usr/local/bin/signum-visual"]
