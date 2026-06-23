# Customer Care Page Styling — Session Notes

## Session: June 2026

### Styling approach
Complete redesign of `care.html` with self-contained `<style>` block (224 lines) covering:
- **Hero section** — gradient background (`linear-gradient(135deg, var(--primary), var(--primary-dark))`), centered heading/subtitle, negative margin overlap with page container for visual depth
- **Tab pills** — pill-style `.care-tabs` with active state using gradient background, inactive state using semi-transparent background
- **FAQ accordion** — `.faq-card` with `.faq-answer-inner` that animates height on `.expanded` class via CSS `max-height` transition
- **Case cards** — `.case-card` with left accent border by status type, status badges with color-coded backgrounds
- **Status badges** — `.badge.badge-{new/progress/resolved/closed/overdue}` with distinct background/text colors
- **Priority dots** — `.priority-dot.{low/medium/high/urgent}` with color-coded dot indicators
- **Form modals** — backdrop blur overlay, centered card with max-height scroll, close button top-right
- **Responsive** — `.care-tabs` wrap on mobile, modal full-screen on small viewports

### Key CSS patterns
```css
/* Gradient hero with overlap */
.care-hero {
    background: linear-gradient(135deg, var(--primary), var(--primary-dark));
    padding: 48px 16px 40px;
    text-align: center;
    margin-bottom: -24px;
}

/* Tab pill activation */
.care-tab.active {
    background: linear-gradient(135deg, var(--primary), var(--primary-dark));
    color: white;
    box-shadow: 0 2px 8px rgba(var(--primary-rgb), 0.3);
}

/* FAQ accordion animation */
.faq-answer-inner {
    max-height: 0;
    overflow: hidden;
    transition: max-height 0.3s ease;
}
.faq-card.expanded .faq-answer-inner {
    max-height: 300px;
}
```

### JS debugging path
1. Page showed "Loading..." forever, no console errors
2. `node --check` on extracted inline script revealed missing `)` in `${esc((c.status || '').replace('_', ' ')}`
3. After fix, FAQs loaded correctly (20 cards)
4. Cases/Enquiries showed "Sign in to view" messages (correct auth-gated behavior for logged-out users)

### Files modified
- `app/templates/care.html` — complete rewrite (1030 lines, 38KB)
- `app/static/js/main.js` — removed legacy care functions (~200 lines removed), added comment

### Design tokens used
All colors reference `var(--primary)`, `var(--primary-dark)`, `var(--bg-card)`, `var(--text-light)` from `style.css`.

### Lessons
- Inline JS `${esc(...)}` template literals need balanced `()` — use `node --check` to verify
- Legacy `main.js` functions conflict with new inline scripts — clean up `main.js` simultaneously
- `docker cp` for templates needs no restart; for JS/CSS files needs `docker restart`
