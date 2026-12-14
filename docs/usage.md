# Usage and configuration

This independent image preserves the official Caddy Alpine container's runtime conventions and adds the upstream [Caddy Layer 4 module](https://github.com/mholt/caddy-l4). It does not include application-specific configuration. New OIDC-enabled releases also include [caddy-oidc](https://github.com/relvacode/caddy-oidc); see [OIDC evaluation configuration](oidc-usage.md) and [security acceptance](oidc-security.md). The historical release used below is Layer-4-only.

The examples below use the first successful public release, [`2.11.9-l4.0.1.3-r2`](https://github.com/ugns/caddy/releases/tag/v2.11.9-l4.0.1.3-r2). No registry credentials are needed to pull the public image. The earlier r1 attempt did not complete attestation or release creation and is not a supported release. Consult the [releases page](https://github.com/ugns/caddy/releases) for published versions and verified image references.

## Pull and verify

The same image reference selects the native Linux AMD64 or ARM64 image automatically. Examples use Podman; equivalent Docker commands may be used.

```sh
IMAGE=ghcr.io/ugns/caddy:2.11.9-l4.0.1.3-r2
podman pull "$IMAGE"
podman run --rm "$IMAGE" caddy version
podman run --rm "$IMAGE" caddy list-modules | grep '^layer4'
```

For production, replace the tag in IMAGE with the immutable OCI index reference in the matching release's `image-reference.txt`. Use the index digest, rather than a platform-specific manifest digest, for portable deployments. No `latest` tag is assumed.

For public releases, the provenance attestation can be verified using a GitHub CLI version with attestation support:

```sh
# IMAGE must contain the published index digest, not a version tag.
gh attestation verify "oci://$IMAGE" --repo ugns/caddy
```

The release also provides per-platform SBOMs, scan reports, licensing evidence, manifests and checksums. Review the published release notes for any limitations.

## Standard HTTP configuration

Create a directory named `caddy-config` and save the following as `caddy-config/Caddyfile`:

```caddyfile
:80 {
    respond "Hello from Caddy"
}
```

Run:

```sh
podman volume create caddy-data
podman volume create caddy-config

podman run -d --name caddy \
  -p 8080:80 \
  -v "$PWD/caddy-config:/etc/caddy:ro,Z" \
  -v caddy-data:/data \
  -v caddy-config:/config \
  "$IMAGE"
curl http://localhost:8080/
```

The example uses a nonprivileged host port. For a public HTTP/HTTPS deployment, configure the domain, DNS, firewall and host port mappings appropriately. Caddy's normal HTTP and automatic HTTPS behavior remains available. Publish UDP port 443 separately if HTTP/3 is needed. On hosts without SELinux, the `Z` mount option may be omitted.

Preserve both named volumes across container replacement. The data volume holds certificates, private keys and other durable state; treat it as sensitive. The config volume contains autosaved configuration. Do not publish the administration endpoint to untrusted networks.

## Layer 4 configuration

The native acceptance tests exercise Layer 4 using Caddy's JSON configuration. The following examples use that same configuration model rather than assuming additional Caddyfile syntax is supported. Consult the upstream module documentation for other matchers, handlers and configuration adapters.

Create a container network named `caddy-backends` and attach a TCP service to it with the DNS name `tcp-backend`, listening on port 9000. The backend is supplied by the operator; this image does not bundle it.

```sh
podman network create caddy-backends
```

Save as `caddy-config/config.json`:

```json
{
  "apps": {
    "layer4": {
      "servers": {
        "tcp": {
          "listen": [":9000"],
          "routes": [
            {
              "handle": [
                {
                  "handler": "proxy",
                  "upstreams": [{"dial": ["tcp-backend:9000"]}]
                }
              ]
            }
          ]
        }
      }
    }
  }
}
```

Validate and start the JSON configuration. Stop and remove the HTTP example container first if reusing its name. Do not remove its persistent volumes unless you intend to discard its state.

```sh
podman run --rm --network caddy-backends \
  -v "$PWD/caddy-config:/etc/caddy:ro,Z" \
  "$IMAGE" caddy validate --config /etc/caddy/config.json

podman run -d --name caddy --network caddy-backends \
  -p 9000:9000 \
  -v "$PWD/caddy-config:/etc/caddy:ro,Z" \
  -v caddy-data:/data \
  -v caddy-config:/config \
  "$IMAGE" caddy run --config /etc/caddy/config.json
```

TCP traffic is forwarded to the backend without HTTP processing. Ensure the host port is available and permitted by your firewall. To run HTTP and Layer 4 together, configure both apps in a single native JSON configuration and use distinct listening addresses/ports unless explicitly configuring a supported shared-listener arrangement.

## TLS termination and PROXY protocol v2

For a backend that explicitly supports and expects PROXY protocol v2, the TLS termination and proxy handlers can be chained. This example uses Caddy's internal CA for local testing and a client TLS hostname of `localhost`. It is not a publicly trusted TLS configuration.

```json
{
  "apps": {
    "tls": {
      "automation": {
        "policies": [
          {
            "subjects": ["localhost"],
            "issuers": [{"module": "internal"}]
          }
        ]
      },
      "certificates": {"automate": ["localhost"]}
    },
    "layer4": {
      "servers": {
        "tls": {
          "listen": [":8443"],
          "routes": [
            {
              "handle": [
                {"handler": "tls", "connection_policies": [{}]},
                {
                  "handler": "proxy",
                  "proxy_protocol": "v2",
                  "upstreams": [{"dial": ["tcp-backend:9000"]}]
                }
              ]
            }
          ]
        }
      }
    }
  }
}
```

Use this configuration in place of the TCP example, publish TCP port 8443 instead of 9000, and configure the backend to consume PROXY v2 headers before interpreting the application protocol. The upstream connection in this example is plaintext after TLS termination. Keep the backend listener private and accept PROXY headers only from trusted proxies. For a local test, configure the client to trust the internal root CA at `/data/caddy/pki/authorities/local/root.crt` inside the container; do not disable TLS verification.

The acceptance tests verify the original source address and port as received by Caddy, with loopback clients using host networking. This does not guarantee the original remote address survives every container network, NAT or intermediate proxy. Verify that property in your own deployment before relying on it for access controls or auditing.

For public TLS deployments, explicitly configure the desired certificate automation policy and ensure the selected challenge and listener configuration are reachable. See the [Caddy TLS documentation](https://caddyserver.com/docs/automatic-https) and upstream Layer 4 documentation. Public ACME issuance is not exercised by the isolated acceptance tests.

## Reload and persistence

Validate the replacement configuration before reloading:

```sh
podman exec caddy caddy validate --config /etc/caddy/config.json
podman exec caddy caddy reload --config /etc/caddy/config.json
```

For the standard Caddyfile example, use `--config /etc/caddy/Caddyfile --adapter caddyfile` with both commands. Reload uses the local administration endpoint; if you change its address, specify the appropriate address when reloading.

Use `podman stop caddy` for graceful shutdown. Keep the data and config volumes when replacing the container. CI exercises configuration reload without restarting the process, persistence across container replacement, explicit resume and graceful shutdown.

## Support boundaries

- This is not an official Caddy image. Refer to upstream Caddy and Layer 4 documentation for their configuration and behavior.
- The native tests cover HTTP reverse proxy, TCP forwarding, internal-CA TLS termination, PROXY v2, reload, persistence and shutdown. Other Layer 4 features may be available but are not individually covered.
- Use [GitHub issues](https://github.com/ugns/caddy/issues) for packaging or release issues. Report upstream software defects to the relevant upstream project.
- For source references, license evidence and redistribution information, see [redistribution review](redistribution.md) and the matching release assets.
