# Nginx Reverse Proxy with Path Prefix Stripping

## Pattern

When multiple FastAPI apps share a single nginx entry point, strip the path prefix before proxying and restore it on redirects.

## Nginx Configuration

```nginx
# Exact /admin → redirect to /admin/ (fixes regex mismatch)
location = /admin {
    return 301 /admin/;
}

# Admin app — strip /admin/ prefix, rewrite redirects back
location /admin/ {
    rewrite ^/admin(/.*)$ $1 break;
    proxy_pass http://gloryev-admin;
    proxy_redirect / /admin/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

# Admin static assets
location /admin/static/ {
    rewrite ^/admin(/.*)$ $1 break;
    proxy_pass http://gloryev-admin;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

## Pitfalls

**1. Bare `/admin` doesn't match `^/admin(/.*)$`**
- The regex requires a `/` after `/admin`, so bare `/admin` falls through to the catch-all location
- **Fix:** Add `location = /admin { return 301 /admin/; }` before the `/admin/` block

**2. Redirects lose the prefix**
- FastAPI `RedirectResponse(url="/dashboard")` returns absolute `/dashboard`
- Browser receives `Location: /dashboard` which misses `/admin/`
- **Fix:** `proxy_redirect / /admin/;` rewrites the response Location header

**3. Template links are absolute**
- All template links/fetch() must include the prefix when behind nginx
- **Fix:** Pass `base_path` to templates and use `{{ base_path }}/path`

## Template Pattern

```python
# In main.py
ADMIN_ROOT_PATH = os.environ.get("ADMIN_ROOT_PATH", "")  # "/admin" for nginx, "" for direct

def template_response(name, context=None):
    ctx = context or {}
    ctx["base_path"] = ADMIN_ROOT_PATH
    # ... render template ...
```

```html
<!-- In templates -->
<a href="{{ base_path }}/dashboard">Dashboard</a>
<script>
  fetch('{{ base_path }}/api/admin/auth/login', {...})
</script>
```

## Environment Configuration

```bash
# For nginx proxy (UAT/production)
ADMIN_ROOT_PATH=/admin

# For direct access (development on port 8020)
ADMIN_ROOT_PATH=
```

## Verification

```bash
# Test login page
curl -s -o /dev/null -w "%{http_code}" http://localhost/admin/
# Expected: 200

# Test redirect after login
curl -s -I -H "Authorization: Bearer *** http://localhost/admin/
# Expected: Location: /admin/dashboard

# Test API through nginx
curl -s http://localhost/admin/api/admin/health
# Expected: {"status":"healthy"}

# Test static assets
curl -s -o /dev/null -w "%{http_code}" http://localhost/admin/static/admin.css
# Expected: 200
```

## Deploying Nginx Changes

```bash
# Hot-deploy nginx config to running container
docker cp nginx.conf mvp_output-nginx-1:/etc/nginx/nginx.conf
docker exec mvp_output-nginx-1 nginx -s reload

# Or recreate container
docker compose up -d --force-recreate nginx
```
