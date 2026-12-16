FROM postgres:16-alpine

ENV POSTGRES_DB=enterprise_monitoring
ENV POSTGRES_USER=monitor_admin
ENV POSTGRES_PASSWORD=monitor_secret

COPY init.sql /docker-entrypoint-initdb.d/01-init.sql

EXPOSE 5432
