FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
# Template: BACKEND_HOST/BACKEND_PORT are envsubst'ed at container start
# (defaults come from the compose file / platform environment variables).
COPY nginx.conf /etc/nginx/templates/default.conf.template
