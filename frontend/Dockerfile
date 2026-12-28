FROM nginx:stable-alpine

COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY home.js /usr/share/nginx/html/home.js
COPY layout.js /usr/share/nginx/html/layout.js
COPY navigation.json /usr/share/nginx/html/navigation.json

COPY site.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
