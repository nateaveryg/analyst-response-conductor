#!/bin/sh
# Zero-Trust Cloud Run OIDC Token Refresher for Conductor v3 Frontend Nginx Proxy
# Fetches a Google-signed OIDC identity token from the GCE Metadata Server for
# AGENT_GATEWAY_URL and injects it via X-Serverless-Authorization (preserving
# any end-user Authorization / Cloud IAP headers). Runs inside /docker-entrypoint.d/
# before Nginx starts and refreshes every 30 minutes via graceful reload.
set -eu

AUTH_INC="/tmp/backend_auth.inc"
AUDIENCE="${AGENT_GATEWAY_URL:-}"
METADATA_HOSTS="metadata.google.internal 169.254.169.254"

# Always initialize a syntactically valid include file so nginx -t passes outside GCP
printf '# Cloud Run OIDC X-Serverless-Authorization header (managed by 40-refresh-oidc-token.sh)\n' > "${AUTH_INC}"

fetch_oidc_token() {
  [ -n "${AUDIENCE}" ] || return 1
  case "${AUDIENCE}" in
    https://*) ;;
    *) return 1 ;;
  esac

  for host in ${METADATA_HOSTS}; do
    url="http://${host}/computeMetadata/v1/instance/service-accounts/default/identity?audience=${AUDIENCE}"
    token="$(wget -qO- -T 5 --header="Metadata-Flavor: Google" "${url}" 2>/dev/null || true)"
    case "${token}" in
      *.*.*)
        printf 'proxy_set_header X-Serverless-Authorization "Bearer %s";\n' "${token}" > "${AUTH_INC}.tmp"
        chmod 644 "${AUTH_INC}.tmp"
        mv -f "${AUTH_INC}.tmp" "${AUTH_INC}"
        echo "[oidc-auth] Acquired OIDC identity token for ${AUDIENCE} via ${host}" >&2
        return 0
        ;;
    esac
  done

  echo "[oidc-auth] Warning: unable to fetch OIDC identity token for ${AUDIENCE}" >&2
  return 1
}

# Initial synchronous fetch before Nginx begins accepting requests
fetch_oidc_token || true

# Background refresher: OIDC tokens expire after 60m; refresh every 30m with one retry
case "${AUDIENCE}" in
  https://*)
    (
      while true; do
        sleep 1800
        if ! fetch_oidc_token; then
          sleep 5
          fetch_oidc_token || true
        fi
        nginx -s reload >/dev/null 2>&1 || true
      done
    ) </dev/null >/dev/null 2>&1 &
    ;;
esac
