FROM php:8.3-apache-bookworm
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer
WORKDIR /opt/signum
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv unzip libonig-dev \
    && docker-php-ext-install pdo_mysql pcntl mbstring \
    && python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt \
    && .venv/bin/playwright install --with-deps chromium \
    && a2enmod rewrite && sed -i 's|/var/www/html|/opt/signum/web/public|g' /etc/apache2/sites-available/000-default.conf \
    && printf '<Directory /opt/signum/web/public>\nOptions FollowSymLinks\nAllowOverride All\nRequire all granted\n</Directory>\n' > /etc/apache2/conf-enabled/signum.conf
COPY deploy/visual-chrome-policy.json /etc/opt/chrome_for_testing/policies/managed/signum.json
COPY deploy/visual-chrome-policy.json /etc/chromium/policies/managed/signum.json
COPY src src
COPY web web
RUN .venv/bin/python -c "from web.sunafil_archivos import AdjuntosSunafil"
WORKDIR /opt/signum/web
RUN install -d -m 1777 /tmp/.X11-unix \
    && mkdir -p bootstrap/cache storage/logs storage/framework/cache/data storage/framework/sessions storage/framework/views ../storage/locks \
    && COMPOSER_ALLOW_SUPERUSER=1 composer install --no-dev --prefer-dist --no-interaction --optimize-autoloader \
    && chown -R www-data:www-data bootstrap/cache storage ../storage
