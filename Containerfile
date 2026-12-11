FROM docker.io/library/caddy:2.11.9-builder-alpine@sha256:eb9c50343f779a125fd9d5fc3fbafcde2bafb6d61454af0bdad174f3a4eb6ae6 AS builder

# renovate: datasource=go depName=github.com/mholt/caddy-l4
ARG LAYER4_VERSION=v0.1.3

# GHSA-fpmh-frq8-7rj8: remove when upstream resolves a fixed version.
# renovate: datasource=go depName=github.com/klauspost/compress
ARG COMPRESS_VERSION=v1.20.5

RUN set -eux; \
    GOTOOLCHAIN=local xcaddy build "$CADDY_VERSION" \
        --with "github.com/mholt/caddy-l4@$LAYER4_VERSION" \
        --replace "github.com/klauspost/compress=github.com/klauspost/compress@$COMPRESS_VERSION" \
        --output /usr/bin/caddy; \
    go version -m /usr/bin/caddy > /tmp/build-info; \
    cat /tmp/build-info; \
    awk -v caddy="$CADDY_VERSION" -v l4="$LAYER4_VERSION" ' \
        $1 == "dep" && $2 == "github.com/caddyserver/caddy/v2" { c++; if ($3 != caddy) exit 1; tracked=1; next } \
        $1 == "dep" && $2 == "github.com/mholt/caddy-l4" { l++; if ($3 != l4) exit 1; tracked=1; next } \
        $1 == "=>" && tracked { exit 1 } \
        { tracked=0 } \
        END { if (c != 1 || l != 1) exit 1 }' /tmp/build-info; \
    awk -v version="$COMPRESS_VERSION" ' \
        $1 == "dep" { selected=($2 == "github.com/klauspost/compress"); if (selected) count++; next } \
        $1 == "=>" && selected { if ($2 != "github.com/klauspost/compress" || $3 != version) exit 1; fixed++; selected=0 } \
        END { if (count != 1 || fixed != 1) exit 1 }' /tmp/build-info; \
    mkdir -p /licenses/caddy /licenses/caddy-l4 /licenses/compress; \
    cp "$(go env GOMODCACHE)/github.com/klauspost/compress@$COMPRESS_VERSION/LICENSE" /licenses/compress/; \
    for module in "caddyserver/caddy/v2@$CADDY_VERSION" "mholt/caddy-l4@$LAYER4_VERSION"; do \
        case "$module" in caddyserver/*) dest=/licenses/caddy ;; *) dest=/licenses/caddy-l4 ;; esac; \
        src="$(go env GOMODCACHE)/github.com/$module"; \
        cp "$src/LICENSE" "$dest/"; \
        if [ -f "$src/NOTICE" ]; then cp "$src/NOTICE" "$dest/"; fi; \
    done

FROM docker.io/library/caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0

# Temporary Alpine 3.24 security remediation; retain only until upstream fixes land.
RUN apk add --no-cache --upgrade \
    busybox=1.37.0-r32 \
    busybox-binsh=1.37.0-r32 \
    ssl_client=1.37.0-r32 \
    libcrypto3=3.5.10-r0 \
    libssl3=3.5.10-r0 \
    zlib=1.4-r0

COPY --from=builder /usr/bin/caddy /usr/bin/caddy
COPY --from=builder /licenses/ /usr/share/licenses/ugns-caddy/
COPY LICENSE NOTICE /usr/share/licenses/ugns-caddy/
RUN setcap cap_net_bind_service=+p /usr/bin/caddy

ARG IMAGE_VERSION=development
ARG VCS_REF=unknown
LABEL org.opencontainers.image.title="Caddy with Layer 4" \
      org.opencontainers.image.description="Caddy with the Layer 4 module" \
      org.opencontainers.image.source="https://github.com/ugns/caddy" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="$IMAGE_VERSION" \
      org.opencontainers.image.revision="$VCS_REF"
