FROM nginx:alpine

COPY . /usr/share/nginx/html/app

RUN printf '%s\n' \
    'server {' \
    '    listen 80;' \
    '    root /usr/share/nginx/html;' \
    '    index index.html;' \
    '' \
    '    location = / {' \
    '        return 302 $scheme://$http_host/app/;' \
    '    }' \
    '' \
    '    location / {' \
    '        try_files $uri $uri/ =404;' \
    '    }' \
    '}' > /etc/nginx/conf.d/default.conf

COPY write-config.sh /docker-entrypoint.d/40-write-config.sh
RUN chmod +x /docker-entrypoint.d/40-write-config.sh

# The script is copied in with the pages above: keep it out of the served site.
RUN rm /usr/share/nginx/html/app/write-config.sh
