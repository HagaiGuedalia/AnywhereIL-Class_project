FROM mcr.microsoft.com/playwright:v1.66.1-noble
WORKDIR /tests
ENV SITE_DIR=/site
COPY tests/browser/package*.json ./
RUN npm ci --ignore-scripts
COPY tests/browser/*.cjs ./
COPY frontend/index.html frontend/guest.html frontend/guest.js /site/
CMD ["npm", "test"]
