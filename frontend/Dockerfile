FROM node:24-alpine AS auth-sdk

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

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
COPY auth.js /usr/share/nginx/html/auth.js
COPY api.js /usr/share/nginx/html/api.js
COPY layout.js /usr/share/nginx/html/layout.js
COPY --from=auth-sdk /app/node_modules/@supabase/supabase-js/dist/umd/supabase.js /usr/share/nginx/html/supabase-client.js
COPY navigation.json /usr/share/nginx/html/navigation.json
COPY 20-supabase-config.sh /docker-entrypoint.d/20-supabase-config.sh
RUN chmod +x /docker-entrypoint.d/20-supabase-config.sh

COPY site.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
