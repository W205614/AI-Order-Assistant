FROM golang:1.27.5-alpine@sha256:373193bcdbf03ded14f4fce730caddd5fd877bebf719d7829c50a75589e45c8d AS build
WORKDIR /src
ENV CGO_ENABLED=0 GOTOOLCHAIN=local GOMAXPROCS=2
ADD --checksum=sha256:5691de55569c79ac40b5ddef0336cfd13f8b50ae85e541f401af16be45b9a270 https://codeload.github.com/prometheus/prometheus/tar.gz/e2e28adeee2c5883d000fc82aca6008cfbf7e96d /tmp/source.tar.gz
ADD --checksum=sha256:000a45231f6dd22a5703218aad3ee11da125c8a44d1824a27670416c07531001 https://github.com/prometheus/prometheus/releases/download/v3.16.0/prometheus-web-ui-3.16.0.tar.gz /tmp/ui.tar.gz
RUN --mount=type=cache,id=ai-order-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=ai-order-go-build,target=/root/.cache/go-build \
    apk add --no-cache bash gzip \
    && tar -xzf /tmp/source.tar.gz --strip-components=1 \
    && tar -xzf /tmp/ui.tar.gz -C web/ui \
    && bash scripts/compress_assets.sh \
    && go get github.com/klauspost/compress@v1.20.3 golang.org/x/net@v0.64.0 golang.org/x/crypto@v0.60.0 \
        go.opentelemetry.io/otel/sdk@v1.47.0 go.opentelemetry.io/otel/trace@v1.47.0 \
    && go mod verify \
    && go test -mod=readonly golang.org/x/net/html golang.org/x/crypto/bcrypt
RUN --mount=type=cache,id=ai-order-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=ai-order-go-build,target=/root/.cache/go-build \
    go build -mod=readonly -p 2 -tags netgo,builtinassets -trimpath \
    -ldflags='-s -w -X github.com/prometheus/common/version.Version=3.16.0 -X github.com/prometheus/common/version.Revision=e2e28adeee2c5883d000fc82aca6008cfbf7e96d -X github.com/prometheus/common/version.Branch=security-xnet0.64.0-xcrypto0.60.0' \
    -o /out/ ./cmd/prometheus ./cmd/promtool \
    && go mod verify

# Retain the upstream user, storage layout, entrypoint and default configuration.
FROM prom/prometheus:v3.16.0@sha256:e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06
COPY --from=build /out/prometheus /bin/prometheus
COPY --from=build /out/promtool /bin/promtool
ARG VCS_REF=development
LABEL org.opencontainers.image.revision=$VCS_REF \
    com.ai-order.security.compress="v1.20.3" \
    com.ai-order.security.x-net="v0.64.0" \
    com.ai-order.security.x-crypto="v0.60.0" \
    com.ai-order.security.otel="v1.47.0"
