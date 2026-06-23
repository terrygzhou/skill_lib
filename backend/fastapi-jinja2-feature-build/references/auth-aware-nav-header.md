# Auth-Aware Nav Header — Twin Span Toggle Pattern

## Session
2026-06-10 — GloryEV CustomerApp homepage update

## Problem
User requested: after sign-in, display "Hello, Terry" greeting next to GloryEV logo, replace "Sign In" button with "Dashboard", and add "Sign Out" link. For unauthenticated users, show "Sign Up" + "Sign In".

## Approach

### HTML Structure (`base.html`)
```html
<nav class="navbar">
    <div class="container">
        <a href="/" class="logo">Glory<span>EV</span></a>
        <span class="greeting" id="greeting"></span>
        <div class="nav-links">
            <!-- ... regular nav links ... -->
            <span class="auth-guest">
                <a href="/signup" class="nav-signup">Sign Up</a>
                <a href="/signin" class="btn-signin">Sign In</a>
            </span>
            <span class="auth-user" style="display:none">
                <a href="/dashboard" class="btn-signin">Dashboard</a>
                <a href="#" class="nav-signout" id="signout-link">Sign Out</a>
            </span>
        </div>
        <!-- menu-toggle for mobile -->
    </div>
</nav>
```

### JavaScript Logic (inline in `base.html`)
```js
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

    const storedName = localStorage.getItem('user_name');
    if (token && storedName) {
        showAuthState(true, storedName);
    } else if (token) {
        fetch('/api/v1/auth/me', {
            headers: { 'Authorization': 'Bearer ' + token }
        })
        .then(r => { if (!r.ok) throw new Error('Unauthorized'); return r.json(); })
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

### CSS (`style.css`)
```css
.greeting {
    display: none;
    font-size: 0.9rem;
    color: var(--text-light);
    margin-right: 12px;
    white-space: nowrap;
}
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

## Supporting Changes

### UserProfile schema — added `full_name`
```python
class UserProfile(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None = None  # ← new
    phone: str | None = None
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None
```

### Seed script — populate `full_name`
```python
users = []
for email, phone, role, full_name in [
    ("terry.zhou@example.com", "0412345678", "user", "Terry Zhou"),
    ("julia.zhou@example.com", "0423456789", "user", "Julia Zhou"),
    ("admin@gloryev.com", "0400000000", "admin", "Admin EV"),
]:
    user = User(id=uuid.uuid4(), email=email, phone=phone, full_name=full_name, ...)
```

### Backfill SQL
```sql
UPDATE users SET full_name = 'Terry Zhou' WHERE email = 'terry.zhou@example.com';
UPDATE users SET full_name = 'Julia Zhou' WHERE email = 'julia.zhou@example.com';
UPDATE users SET full_name = 'Admin EV' WHERE email = 'admin@gloryev.com';
```

## Key Design Decisions
- **Twin spans** over DOM manipulation — always present both states in HTML, toggle visibility. Survives page navigation without re-fetching.
- **`/api/v1/auth/me`** for full_name — User model has `full_name`; Customer model has `first_name`/`last_name`. Using auth endpoint avoids requiring both.
- **localStorage cache** — `user_name` stored on first fetch prevents API call on every page load.
- **Sign out** clears all auth keys atomically — prevents orphaned state.
