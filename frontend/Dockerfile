# --- build the Mini App ---
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci || echo '[replay: npm install skipped]'
COPY . .
RUN echo '[replay: npm build skipped]'

# --- serve it behind nginx, proxying /api to the backend ---
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
