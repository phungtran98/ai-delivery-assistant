#!/usr/bin/env bash
set -euo pipefail

name=delivery-w7-public-ip
config=/opt/delivery-w7/public-ip-proxy
network=delivery-w7_default
# Pin chỉ mục multi-arch đã kiểm tra có bản ARM64.
image=caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0

exec 9>/opt/delivery-w7/public-ip-proxy.lock
flock -n 9 || { echo "A proxy change is already running"; exit 3; }

if [[ "${W7_PROXY_OPERATION:-start}" == stop ]]; then
    if docker container inspect "$name" >/dev/null 2>&1; then
        docker stop "$name" >/dev/null
    fi
    echo "W7 public proxy stopped"
    exit 0
fi

ip=${W7_PUBLIC_IPV4:?Expected the approved public IPv4}
[[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || { echo "Invalid IPv4"; exit 2; }
imds=http://169.254.169.254/latest
token=$(curl --fail --silent --show-error --max-time 5 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' "$imds/api/token")
actual_ip=$(curl --fail --silent --show-error --max-time 5 -H "X-aws-ec2-metadata-token: $token" "$imds/meta-data/public-ipv4")
[[ "$ip" == "$actual_ip" ]] || { echo "EC2 public IPv4 changed; review Terraform again"; exit 2; }
curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8000/readyz >/dev/null
docker network inspect "$network" >/dev/null

install -d -m 0755 "$config"
candidate=$(mktemp "$config/Caddyfile.XXXXXX")
trap 'rm -f "$candidate"' EXIT
# HTTP chỉ dùng cho ACME và chuyển hướng. Reverse proxy chỉ phục vụ các route W7.
cat > "$candidate" <<EOF
{
	default_sni $ip
	servers {
		protocols h1 h2
	}
}

https://$ip {
	tls {
		issuer acme {
			dir https://acme-v02.api.letsencrypt.org/directory
			profile shortlived
			disable_tlsalpn_challenge
		}
	}
	@workspace path / /workspace-assets/* /healthz /readyz /session /search /ask /sprint-analysis /reports /reports/*
	handle @workspace {
		reverse_proxy api:8000
	}
	handle {
		respond 404
	}
}
EOF
chmod 0644 "$candidate"
docker run --rm --network none --mount "type=bind,source=$candidate,target=/tmp/Caddyfile,readonly" "$image" \
    caddy adapt --config /tmp/Caddyfile --adapter caddyfile >/dev/null
mv -f "$candidate" "$config/Caddyfile"

if docker container inspect "$name" >/dev/null 2>&1; then
    if [[ "$(docker inspect --format '{{.State.Running}}' "$name")" == true ]]; then
        docker exec "$name" caddy reload --config /etc/w7-caddy/Caddyfile --adapter caddyfile
    else
        docker start "$name" >/dev/null
    fi
else
    docker run -d --name "$name" --restart unless-stopped --network "$network" \
        --publish 80:80/tcp --publish 443:443/tcp \
        --mount "type=bind,source=$config,target=/etc/w7-caddy,readonly" \
        --volume "$name-tls:/data" --volume "$name-config:/config" \
        --log-driver local --log-opt max-size=5m --log-opt max-file=2 "$image" \
        caddy run --config /etc/w7-caddy/Caddyfile --adapter caddyfile >/dev/null
fi
printf 'W7 proxy started for https://%s/\n' "$ip"
