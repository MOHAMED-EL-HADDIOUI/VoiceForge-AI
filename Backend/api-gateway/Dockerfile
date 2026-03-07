FROM traefik:v3.1

COPY traefik/traefik.yml /etc/traefik/traefik.yml
COPY traefik/dynamic.yml /etc/traefik/dynamic.yml

EXPOSE 8080 8082

HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD traefik healthcheck --ping
