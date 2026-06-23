# Auth-Aware Header UI

## Complete IIFE Template (base.html)

```javascript
// Auth state management: greeting, dashboard, sign out
(function() {
    const greetingEl = document.getElementById('greeting');
    const guestSpan = document.querySelector('.auth-guest');
    const userSpan = document.querySelector('.auth-user');
    const signoutLink = document.getElementById('signout-link');
    const token = localStorage.getItem('access_token');

    function showAuthState(isAuthenticated, name) {
        if (isAuthenticated) {
            greetingEl.textContent = 'Hello, ' + (name || '');
            greetingEl.style.display = 'inline';
            guestSpan.style.display = 'none';
            userSpan.style.display = 'inline-flex';
            userSpan.style.gap = '16px';
            userSpan.style.alignItems = 'center';
        } else {
            greetingEl.textContent = '';
            greetingEl.style.display = 'none';
            guestSpan.style.display = 'inline-flex';
            guestSpan.style.gap = '16px';
            guestSpan.style.alignItems = 'center';
            userSpan.style.display = 'none';
        }
    }

    // Sign out handler
    if (signoutLink) {
        signoutLink.addEventListener('click', function(e) {
            e.preventDefault();
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            localStorage.removeItem('user_name');
            showAuthState(false);
            window.location.href = '/';
        });
    }

    // Check stored name first, then fetch from API
    const storedName = localStorage.getItem('user_name');
    if (token && storedName) {
        showAuthState(true, storedName);
    } else if (token) {
        // Fetch user profile to get name
        fetch('/api/v1/auth/me', {
            headers: { 'Authorization': 'Bearer ' + token }
        })
        .then(r => {
            if (!r.ok) throw new Error('Unauthorized');
            return r.json();
        })
        .then(profile => {
            const name = profile.full_name || profile.email.split('@')[0];
            localStorage.setItem('user_name', name);
            showAuthState(true, name);
        })
        .catch(() => showAuthState(false));
    } else {
        showAuthState(false);
    }
})();
```

## HTML Structure (base.html navbar)

```html
<nav class="navbar">
    <div class="container">
        <a href="/" class="logo">Glory<span>EV</span></a>
        <span class="greeting" id="greeting"></span>
        <div class="nav-links">
            <!-- ... other nav links ... -->
            <span class="auth-guest">
                <a href="/signin" class="btn-signin">Sign In</a>
            </span>
            <span class="auth-user" style="display:none">
                <a href="/dashboard" class="btn-signin">Dashboard</a>
                <a href="#" class="nav-signout" id="signout-link">Sign Out</a>
            </span>
        </div>
        <!-- mobile toggle -->
    </div>
</nav>
```

## CSS (style.css)

```css
/* Greeting */
.greeting {
    display: none;
    font-size: 0.9rem;
    color: var(--text-light);
    margin-right: 12px;
    white-space: nowrap;
}
/* Auth state spans */
.auth-guest, .auth-user {
    display: inline-flex;
    gap: 16px;
    align-items: center;
}
.auth-guest a { white-space: nowrap; }
.auth-user .nav-signout {
    color: var(--text);
    font-weight: 500;
    cursor: pointer;
    white-space: nowrap;
}
.auth-user .nav-signout:hover { color: #D32F2F; }
```

## Schema Requirements

### UserProfile (schemas/user.py)
```python
class UserProfile(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None = None
    phone: str | None = None
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None
```

### Seed Data (seed_all.py)
```python
users = []
for email, phone, role, full_name in [
    ("terry.zhou@example.com", "0412345678", "user", "Terry Zhou"),
    ("julia.zhou@example.com", "0423456789", "user", "Julia Zhou"),
    ("admin@gloryev.com", "0400000000", "admin", "Admin EV"),
]:
    user = User(
        id=uuid.uuid4(),
        email=email,
        phone=phone,
        full_name=full_name,
        password_hash=hash_password("password123"),
        role=role,
    )
    session.add(user)
    users.append(user)
```

## Deployment Checklist

1. Patch `base.html` (HTML + JS)
2. Patch `style.css` (greeting + auth spans)
3. Patch `schemas/user.py` (add `full_name`)
4. Patch `seed_all.py` (populate `full_name`)
5. Deploy: `docker cp` all files to container
6. Backfill existing DB: `UPDATE users SET full_name = ...`
7. Restart container, verify `/api/v1/auth/me` returns `full_name`
8. Test: visit `/` as guest → "Sign In" visible
9. Test: sign in → "Hello, Terry" + "Dashboard" + "Sign Out" visible