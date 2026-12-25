# Spring Boot orchestration API
#
# Build context: repository root, so that database/migrations can be packaged.
#   docker build -f springboot/Dockerfile -t telco-churn-api .

FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /workspace/springboot

# Cache dependencies separately from the source code.
COPY springboot/pom.xml ./pom.xml
RUN mvn -q -B dependency:go-offline

COPY springboot/src ./src
COPY database/migrations ../database/migrations

RUN mvn -q -B package -DskipTests


FROM eclipse-temurin:21-jre-alpine AS runtime

RUN apk add --no-cache curl \
    && addgroup -S -g 10002 app \
    && adduser -S -u 10002 -G app app

WORKDIR /app

# --chown avoids a `chown -R` layer that would store the JAR twice.
COPY --from=build --chown=app:app /workspace/springboot/target/telco-churn-api-*.jar app.jar

USER 10002:10002

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8080/actuator/health || exit 1

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
