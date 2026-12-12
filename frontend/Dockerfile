# syntax=docker/dockerfile:1

# ---------- Stage 1: build the SPA ----------
FROM node:22-alpine AS build

WORKDIR /app

# Reproducible install: the lockfile is required.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# VITE_API_URL is baked into the bundle at build time.
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=${VITE_API_URL}

RUN npm run build

# Render the nginx security-headers snippet: CSP connect-src must allow the API
# origin (scheme://host[:port]) the bundle talks to. A relative/empty VITE_API_URL
# means same-origin, which 'self' already covers.
RUN case "$VITE_API_URL" in \
      http://*|https://*) API_ORIGIN="$(printf '%s' "$VITE_API_URL" | sed -E 's|^([A-Za-z][A-Za-z0-9+.-]*://[^/?]+).*$|\1|')" ;; \
      *) API_ORIGIN="" ;; \
    esac \
    && if ! printf '%s\n' "$API_ORIGIN" | grep -Eq '^(https?://[A-Za-z0-9.:-]+)?$'; then \
         echo "Refusing to render CSP: invalid API origin '$API_ORIGIN'" >&2; exit 1; \
       fi \
    && sed "s|\${API_ORIGIN}|${API_ORIGIN}|g" security-headers.conf.template > security-headers.conf \
    && echo "CSP connect-src API origin: '${API_ORIGIN}'"

# ---------- Stage 2: serve with unprivileged nginx (port 8080, non-root) ----------
FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/security-headers.conf /etc/nginx/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
