# syntax=docker/dockerfile:1.7
# Rebuild gosu 1.20 with the patched Go standard library and x/sys dependency.
FROM golang:1.27.5-alpine@sha256:373193bcdbf03ded14f4fce730caddd5fd877bebf719d7829c50a75589e45c8d AS gosu-build
WORKDIR /src/gosu
ADD --checksum=sha256:2b70da8a5480fafedc16bb1fc91b572f064d03df736cbd91a616af2f1b66ab51 https://codeload.github.com/tianon/gosu/tar.gz/29b939aa5bd4dc588af765b8248f6e39150d2565 /tmp/gosu.tar.gz
RUN tar -xzf /tmp/gosu.tar.gz --strip-components=1 -C /src/gosu
COPY go.mod go.sum ./
RUN go mod download \
    && CGO_ENABLED=0 go build -mod=readonly -trimpath -buildvcs=false -ldflags='-s -w' -o /out/gosu .

FROM scratch AS runtime-rpms
ADD --checksum=sha256:a43e19eabea6162c627920573aa0356a88443ea8228c07d65a631cac4e1346ec https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/openssl-3.5.10-1.0.1.el9_9.x86_64.rpm /runtime-rpms/openssl-3.5.10-1.0.1.el9_9.x86_64.rpm
ADD --checksum=sha256:697a7a06d1b884a2f945645edcc749fdde017f4464fd3c14f0a5408cccaf7f17 https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/openssl-libs-3.5.10-1.0.1.el9_9.x86_64.rpm /runtime-rpms/openssl-libs-3.5.10-1.0.1.el9_9.x86_64.rpm
ADD --checksum=sha256:4a83bf63354bba5c222b072f98aefcb37d217a28510df32c34920e5e72918658 https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/glib2-2.68.4-29.el9_9.2.x86_64.rpm /runtime-rpms/glib2-2.68.4-29.el9_9.2.x86_64.rpm
ADD --checksum=sha256:cbf291f55a8742b6176d6ff8dc9bfe580f23612c93fe3c7407271d1a53cc3f52 https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/gnupg2-2.3.3-6.el9_9.x86_64.rpm /runtime-rpms/gnupg2-2.3.3-6.el9_9.x86_64.rpm
ADD --checksum=sha256:94288bd06c95526f4ab4db902c00778dea12386fd7b0b9ec92ffd34218b247bf https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/libzstd-1.5.5-1.el9_9.1.x86_64.rpm /runtime-rpms/libzstd-1.5.5-1.el9_9.1.x86_64.rpm
ADD --checksum=sha256:0ad7732acc9c5d38250b79bcbcf3550a6a9f922238894673d92dbc1a2de2bc38 https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/rpm-4.16.1.3-45.el9_9.x86_64.rpm /runtime-rpms/rpm-4.16.1.3-45.el9_9.x86_64.rpm
ADD --checksum=sha256:31c2c1d86a4ac901f3be9b1b97d51d639b9854af0d9c6eb7b111a98ceafd2cde https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/rpm-libs-4.16.1.3-45.el9_9.x86_64.rpm /runtime-rpms/rpm-libs-4.16.1.3-45.el9_9.x86_64.rpm
ADD --checksum=sha256:b03b465e102b068b95c59be1972aad94290a84d962412bce86b4cec170a655f7 https://yum.oracle.com/repo/OracleLinux/OL9/baseos/latest/x86_64/getPackage/zstd-1.5.5-1.el9_9.1.x86_64.rpm /runtime-rpms/zstd-1.5.5-1.el9_9.1.x86_64.rpm

FROM mysql:8.4.13.1@sha256:32e5836cf9530d670b55a27114f647c7d6bca27efacb87b47f83b41e7362c378
LABEL org.opencontainers.image.base.name="mysql:8.4.13.1@sha256:32e5836cf9530d670b55a27114f647c7d6bca27efacb87b47f83b41e7362c378" \
      io.ai-order.gosu.source="https://github.com/tianon/gosu/tree/29b939aa5bd4dc588af765b8248f6e39150d2565" \
      io.ai-order.gosu.go-version="1.27.5"
# mysql-shell is unused by the official entrypoint, MySQL server and backup client.
# Uninstall through RPM tooling; keep the package database available to vulnerability scanners.
# Apply signed, pinned BaseOS fixes offline without changing the MySQL server version.
RUN --mount=from=runtime-rpms,source=/runtime-rpms,target=/runtime-rpms,ro \
    microdnf --disablerepo='*' remove -y mysql-shell \
    && rpm --checksig --verbose /runtime-rpms/*.rpm \
    && rpm -Uvh --test /runtime-rpms/*.rpm \
    && rpm -Uvh /runtime-rpms/*.rpm \
    && microdnf clean all \
    && ! rpm -q mysql-shell \
    && command -v mysqld \
    && command -v mysql \
    && command -v mysqldump \
    && command -v mysqladmin
COPY --from=gosu-build --chmod=0755 /out/gosu /usr/local/bin/gosu
COPY --chmod=0644 provision-users.sql /usr/local/share/ai-order/provision-users.sql
COPY --chmod=0644 init-users.sh /docker-entrypoint-initdb.d/01-ai-order-users.sh
RUN chmod 755 /usr/local/share/ai-order
RUN gosu --version \
    && test "$(gosu mysql id -u)" = "$(id -u mysql)" \
    && mysqld --version \
    && mysql --version \
    && mysqldump --version \
    && mysqladmin --version

