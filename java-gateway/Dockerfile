FROM maven:3.9-eclipse-temurin-21@sha256:8f6ac126f7810bb5549c4cd122d2bf0e9cda5bdeb0838aa928f09e779fd8bef8 AS build
WORKDIR /app
COPY pom.xml .
COPY src ./src
RUN --mount=type=cache,target=/root/.m2/repository,sharing=locked \
    --mount=type=secret,id=maven_settings \
    set --; \
    if [ -f /run/secrets/maven_settings ]; then set -- -C -s /run/secrets/maven_settings; fi; \
    mvn "$@" -B -ntp -Dmaven.wagon.http.retryHandler.count=3 -Daether.connector.http.retryHandler.count=3 -Dmaven.test.skip=true package

FROM eclipse-temurin:25-jre-alpine@sha256:69c2a26e9894016e274c880fa542956d005b3755f84db765145185e87405bd89 AS runtime
WORKDIR /app
# The application starts Java directly and uses its default or explicit truststore.
# The unused upstream dynamic-CA entrypoint is the only consumer of this P11 group.
RUN apk upgrade --no-cache \
    && apk add --no-cache curl \
    && apk del p11-kit-trust p11-kit \
    && test ! -e /usr/lib/libp11-kit.so.0 \
    && rm /__cacert_entrypoint.sh
COPY --from=build /app/target/*.jar app.jar
COPY --from=build /app/target/classes/META-INF/sbom/application.cdx.json runtime-bom.json
RUN addgroup -S -g 10001 app && adduser -D -H -u 10001 -G app app \
    && mkdir -p /app/media && chown app:app /app /app/media
USER 10001:10001
EXPOSE 9090
ARG VCS_REF=development
LABEL org.opencontainers.image.revision=$VCS_REF
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
