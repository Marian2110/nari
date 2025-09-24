# Multi-stage build for Vue.js frontend
FROM node:22-alpine AS build-stage

# Set working directory
WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY . .

# Build the application
RUN npm run build

# Production stage with nginx
FROM nginx:alpine AS production-stage

# Install gettext for envsubst
RUN apk add --no-cache gettext

# Copy built app from build stage
COPY --from=build-stage /app/dist /usr/share/nginx/html

# Copy nginx template configuration
COPY nginx.conf /etc/nginx/templates/default.conf.template

# Set default backend URL for local development
ENV BACKEND_URL=http://localhost:8080

# Expose port 80
EXPOSE 80

# Start nginx with environment variable substitution
CMD ["/bin/sh", "-c", "envsubst '${BACKEND_URL}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf && nginx -g 'daemon off;'"]
