FROM php:8.3-cli
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends unzip libonig-dev libsqlite3-dev \
    && docker-php-ext-install mbstring pdo_sqlite \
    && mkdir -p storage/logs database/data bootstrap/cache \
    && chown -R www-data:www-data /app
COPY --chown=www-data:www-data . .
USER www-data
RUN mkdir -p storage/framework/views storage/framework/sessions storage/framework/cache/data \
    && composer install --no-dev --prefer-dist --no-interaction --optimize-autoloader
CMD ["sh","-ec","touch database/data/demo.sqlite && php artisan migrate --force && php -S 0.0.0.0:8181 -t public"]
