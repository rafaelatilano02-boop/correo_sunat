FROM signum-sol:local
USER root
RUN apt-get update && apt-get install -y --no-install-recommends xvfb x11vnc novnc websockify \
    && rm -rf /var/lib/apt/lists/*
# Playwright puede instalar Google Chrome for Testing o Chromium según la versión y la arquitectura.
COPY deploy/visual-chrome-policy.json /etc/opt/chrome_for_testing/policies/managed/signum.json
COPY deploy/visual-chrome-policy.json /etc/chromium/policies/managed/signum.json
COPY deploy/visual.sh /usr/local/bin/signum-visual
RUN chmod 755 /usr/local/bin/signum-visual
USER www-data
WORKDIR /opt/signum/web
CMD ["/usr/local/bin/signum-visual"]
