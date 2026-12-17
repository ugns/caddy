FROM docker.io/library/caddy:2.11.9-builder-alpine@sha256:9b3b78b3c3217d80a9c3b1ed0bef225f88a08b13b6ab49d2acb9c25236ce2d8b AS builder

# renovate: datasource=go depName=github.com/mholt/caddy-l4
ARG LAYER4_VERSION=v0.1.3

# renovate: datasource=go depName=github.com/relvacode/caddy-oidc
ARG OIDC_VERSION=v0.5.0

# GHSA-fpmh-frq8-7rj8: remove when upstream resolves a fixed version.
# renovate: datasource=go depName=github.com/klauspost/compress
ARG COMPRESS_VERSION=v1.21.0

COPY scripts/collect-licenses.go /tmp/collect-licenses.go
RUN set -eux; \
    GOTOOLCHAIN=local xcaddy build "$CADDY_VERSION" \
        --with "github.com/mholt/caddy-l4@$LAYER4_VERSION" \
        --with "github.com/relvacode/caddy-oidc@$OIDC_VERSION" \
        --replace "github.com/klauspost/compress=github.com/klauspost/compress@$COMPRESS_VERSION" \
        --output /usr/bin/caddy; \
    go version -m /usr/bin/caddy > /tmp/build-info; \
    cat /tmp/build-info; \
    awk -v caddy="$CADDY_VERSION" -v l4="$LAYER4_VERSION" -v oidc="$OIDC_VERSION" ' \
        $1 == "dep" && $2 == "github.com/caddyserver/caddy/v2" { c++; if ($3 != caddy) exit 1; tracked=1; next } \
        $1 == "dep" && $2 == "github.com/mholt/caddy-l4" { l++; if ($3 != l4) exit 1; tracked=1; next } \
        $1 == "dep" && $2 == "github.com/relvacode/caddy-oidc" { o++; if ($3 != oidc) exit 1; tracked=1; next } \
        $1 == "=>" && tracked { exit 1 } \
        { tracked=0 } \
        END { if (c != 1 || l != 1 || o != 1) exit 1 }' /tmp/build-info; \
    awk -v version="$COMPRESS_VERSION" ' \
        $1 == "dep" { selected=($2 == "github.com/klauspost/compress"); if (selected) count++; next } \
        $1 == "=>" && selected { if ($2 != "github.com/klauspost/compress" || $3 != version) exit 1; fixed++; selected=0 } \
        END { if (count != 1 || fixed != 1) exit 1 }' /tmp/build-info; \
    GOTOOLCHAIN=local go run /tmp/collect-licenses.go /usr/bin/caddy /licenses

FROM docker.io/library/caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0

# Temporary Alpine 3.24 security remediation; retain only until upstream fixes land.
RUN apk add --no-cache --upgrade \
    busybox=1.37.0-r35 \
    busybox-binsh=1.37.0-r35 \
    ssl_client=1.37.0-r35 \
    libcrypto3=3.5.10-r0 \
    libssl3=3.5.10-r0 \
    zlib=1.4-r0

COPY --from=builder /usr/bin/caddy /usr/bin/caddy
COPY --from=builder /licenses/ /usr/share/licenses/ugns-caddy/
COPY LICENSE NOTICE /usr/share/licenses/ugns-caddy/
RUN setcap cap_net_bind_service=+p /usr/bin/caddy

ARG IMAGE_VERSION=development
ARG VCS_REF=unknown
LABEL org.opencontainers.image.title="Caddy with Layer 4 and OIDC" \
      org.opencontainers.image.description="Caddy with Layer 4 and OIDC modules" \
      org.opencontainers.image.source="https://github.com/ugns/caddy" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="$IMAGE_VERSION" \
      org.opencontainers.image.revision="$VCS_REF"
