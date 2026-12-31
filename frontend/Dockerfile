FROM nginx:stable-alpine

COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY home.js /usr/share/nginx/html/home.js
COPY shabbat-date-picker.js /usr/share/nginx/html/shabbat-date-picker.js
COPY localities.js /usr/share/nginx/html/localities.js
COPY locality-picker.js /usr/share/nginx/html/locality-picker.js
COPY hosting-request.js /usr/share/nginx/html/hosting-request.js
COPY host-form.js /usr/share/nginx/html/host-form.js
COPY host-data.js /usr/share/nginx/html/host-data.js
COPY site-notice.js /usr/share/nginx/html/site-notice.js
COPY host-apply.js /usr/share/nginx/html/host-apply.js
COPY admin-hosts.js /usr/share/nginx/html/admin-hosts.js
COPY host-profile.js /usr/share/nginx/html/host-profile.js
COPY layout.js /usr/share/nginx/html/layout.js
COPY navigation.json /usr/share/nginx/html/navigation.json

COPY site.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
