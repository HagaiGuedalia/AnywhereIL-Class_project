FROM mcr.microsoft.com/playwright:v1.66.1-noble
WORKDIR /tests
COPY tests/full-browser/package*.json ./
RUN npm ci --ignore-scripts
COPY tests/full-browser/*.cjs ./
CMD ["npm", "test"]
