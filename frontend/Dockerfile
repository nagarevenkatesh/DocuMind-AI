# ==============================================================================
# DocuMind AI — Frontend Multi-Stage Production Dockerfile
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Node Build Environment
# ------------------------------------------------------------------------------
FROM node:24-alpine AS builder

WORKDIR /app

# Copy package manifests first for efficient dependency layer caching
COPY package.json package-lock.json ./

# Install npm dependencies
RUN npm ci

# Copy configuration and source files
COPY index.html ./
COPY vite.config.js ./
COPY tailwind.config.js ./
COPY postcss.config.js ./
COPY src/ ./src/

# Build static production bundle via Vite
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Nginx Production Server
# ------------------------------------------------------------------------------
FROM nginx/nginx-unprivileged:1.31-alpine AS runner

# Copy custom Nginx configuration with SPA routing and API reverse proxy
COPY nginx.conf /etc/nginx/nginx.conf
COPY nginx-snippets/documind-proxy.conf /etc/nginx/snippets/documind-proxy.conf

# Copy compiled production bundle from Stage 1
COPY --from=builder /app/dist /usr/share/nginx/html

# Validate the effective config during image build.
RUN nginx -t

# Expose unprivileged HTTP port
EXPOSE 8080

# Container liveness health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://127.0.0.1:8080/ || exit 1

# Start Nginx in foreground
CMD ["nginx", "-g", "daemon off;"]
