---
name: htmx-v4
description: >
  Build, refactor, and debug hypermedia-driven web applications using HTMX v4 (https://four.htmx.org),
  semantic HTML5 (MDN), vanilla CSS, and HTML partial endpoints (including Firebase Cloud Functions).
  Trigger whenever adding or modifying HTMX v4 hx-* attributes, <hx-partial> tags, HX-* headers,
  server-rendered HTML fragments, or hypermedia UI states. For legacy htmx 2.x codebases, use the htmx skill instead.
---

# HTMX v4 & Hypermedia Architecture Skill

> **Authoritative Source & LLM Full Reference:**
> - Complete offline reference file: [`references/llms-full.txt`](references/llms-full.txt) (sourced from `https://four.htmx.org/llms-full.txt`).
> - Official docs: `https://four.htmx.org/docs`, `https://four.htmx.org/reference`, `https://four.htmx.org/patterns`.

---

## 1. Core Philosophy & Strict Separation of Concerns
You are building a **Hypermedia-Driven Application (HDA)** where **Hypertext is the Engine of Application State (HATEOAS)**. Follow a strict three-way separation of concerns:

1. **Structure & State (Semantic HTML + HTMX v4):**
   - Server responses MUST return clean, semantic HTML fragments—never JSON payloads parsed on the client to build DOM nodes.
   - Always choose native semantic HTML elements first (`<dialog>`, `<details>`, `<summary>`, `<output>`, `<fieldset>`, `<nav>`, `<article>`, `<section>`, `<search>`, `<form>`).
   - Consult `https://developer.mozilla.org/en-US/docs/Web/HTML` as the authoritative fallback for HTML element semantics, native form validation attributes, and accessibility roles.
2. **Presentation (Vanilla CSS Only):**
   - Use modern **Vanilla CSS** (CSS Custom Properties, native CSS Nesting, `:has()`, `:is()`, `@layer`, Grid/Flexbox, and View Transitions).
   - Style elements using semantic tag selectors, contextual hierarchy, `[aria-*]` states, and data attributes before introducing utility classes.
   - Never introduce Tailwind, Bootstrap, CSS-in-JS, or inline `style="..."` attributes unless dynamically setting a single CSS custom property (e.g., `style="--progress: 45%"`).
3. **Behavior (HTMX v4 Declarative Attributes):**
   - Reference `https://four.htmx.org` and [`references/llms-full.txt`](references/llms-full.txt) as the source of truth.
   - Client-side JavaScript is strictly a last resort for browser-only APIs (e.g., Canvas/WebGL, clipboard, native `<dialog>.showModal()`, WebRTC).

---

## 2. Critical HTMX v4 Rules & Breaking Changes from v2

HTMX v4 is a ground-up rewrite built on native `fetch()`. Always enforce v4 semantics and never generate deprecated v2 code:

### A. Explicit Attribute Inheritance (`:inherited` & `:append`)
Attributes **do not inherit implicitly** in HTMX v4.
- Add `:inherited` to any attribute placed on a parent container that children should inherit:
  ```html
  <section hx-target:inherited="#main-panel" hx-confirm:inherited="Delete this record?">
    <button hx-delete="/api/items/1">Delete Item 1</button>
  </section>
  ```
- Use `:append` when a child needs to append to an inherited attribute value rather than overwrite it:
  ```html
  <form hx-include:append=".extra-filter">...</form>
  ```
- Combine both (`:inherited:append`) only when descendants of that child should also inherit the combined value.
- *Note:* Verbs (`hx-get`, `hx-post`, etc.), `hx-action`, and `hx-trigger` are never inherited, even with inheritance enabled.

### B. Error Responses Swap by Default & `hx-status`
In HTMX v4, **all HTTP responses swap into the DOM** (including `4xx` and `5xx`), except `204 No Content` and `304 Not Modified` (`htmx.config.noSwap = [204, 304]`).
- Return valid HTML fragments for validation errors (`422`) and server errors (`500`).
- Use `hx-status:CODE` (with HCON syntax) to route status codes to specific targets, swaps, or selections:
  ```html
  <form hx-post="/api/contacts"
        hx-target="#contact-list"
        hx-swap="beforeend"
        hx-status:422="target:#form-errors swap:innerHTML"
        hx-status:5xx="target:#toast-container swap:beforeend push:false">
    ...
  </form>
  ```

### C. Multi-Target Updates with `<hx-partial>`
Prefer `<hx-partial>` over legacy `hx-swap-oob` when updating multiple DOM regions from a single response. In v4, the **main target swaps first**, followed by `<hx-partial>` and OOB elements in document order.
```html
<!-- Main swap content (optional; if omitted, main target is untouched) -->
<li id="item-42">Saved Item</li>

<!-- Secondary partial updates using IDs or relative extended selectors -->
<hx-partial hx-target="#item-count" hx-swap="innerHTML">42</hx-partial>
<hx-partial hx-target="closest dialog" hx-swap="outerHTML"></hx-partial>
```

### D. Built-in Morph Swaps (`innerMorph`, `outerMorph`, `outerSync`)
Idiomorph is built directly into HTMX v4 core—no external extension script is required.
- **`hx-swap="innerMorph"`**: Morphs the children of the target element, preserving existing nodes, focus, inputs, and selection state.
- **`hx-swap="outerMorph"`**: Morphs the target element itself and its attributes.
- **`hx-swap="outerSync"`**: Morphs the target's attributes, then replaces its children.
- Assign stable `id` attributes to key child elements inside morphed containers.
- Use `hx-morph-skip` to freeze elements during morph, or `hx-morph-skip-children` to update attributes while preserving children.
- Under strict CSP, add `"style"` to `htmx.config.morphIgnore` if morphing elements with dynamic style properties.

### E. Renamed Attributes, Headers & Events in v4
Never generate deprecated v2 names:
| Purpose | HTMX v4 (USE THIS) | HTMX v2 (DEPRECATED - DO NOT USE) |
| :--- | :--- | :--- |
| Disable element during flight | `hx-disable="this"` (or selector) | `hx-disabled-elt` |
| Ignore/skip HTMX processing | `hx-ignore` | `hx-disable` |
| Lifecycle events | Colon-delimited: `htmx:before:request`, `htmx:after:swap`, `htmx:config:request`, `htmx:response:error` | `htmx:beforeRequest`, `htmx:afterSwap`, `htmx:configRequest` |
| Inline event handlers | `hx-on:<event>` (e.g. `hx-on:click="..."`, `hx-on::after:swap="..."`) | `hx-on::after-swap="..."` |
| Triggering element header | `HX-Source` (format: `tag#id`, e.g. `button#save`) | `HX-Trigger` / `HX-Trigger-Name` (request headers) |
| Request type header | `HX-Request-Type` (`partial` or `full`) | Manual target inspection |
| History restore header | `HX-History-Restore-Request` ("true") | `HX-History-Restore-Request` |
| `hx-delete` form payload | Excludes enclosing form by default; add `hx-include="closest form"` if needed | Included enclosing form automatically |
| Request queuing | Use `hx-sync` exclusively | `hx-trigger="click queue:all"` (removed) |

### F. HCON (htmx Configuration Object Notation)
Modifiers in `hx-swap`, `hx-trigger`, `hx-config`, `hx-status`, and `hx-vals` use HCON:
- Quote any selector or value containing spaces or commas:
  ```html
  <input type="search" name="q" hx-get="/api/search" hx-trigger="input changed delay:300ms, keyup from:'body .shortcut'">
  ```

### G. Per-Request Configuration with `hx-config`
Use `hx-config` to tune `fetch()` parameters directly on elements:
```html
<button hx-post="/api/heavy-action" hx-config="timeout:5s cache:no-cache credentials:same-origin">Submit</button>
```
Supported options: `timeout`, `credentials`, `cache`, `redirect`, `referrer`, `integrity`, `validate`.  
*Security Note:* `mode` cannot be set via `hx-config`; it is enforced globally via `htmx.config.mode` (default `"same-origin"`).

### H. History Navigation in v4
In HTMX v4, browser back/forward navigation does **not** rely on a local cache snapshot by default; it issues a request to the server with header `HX-History-Restore-Request: true` to get the fresh full page.  
If local caching is desired, use the official `hx-history-cache` extension.

### I. JavaScript & Inline Event Scripting
- Inline handlers: `hx-on:<event>` exposes `this`, `event`, and all properties of `event.detail` (including `ctx`, the request context), plus all `htmx.*` methods directly without prefix (`find()`, `timeout()`, `swap()`, `trigger()`).
- Global API: `htmx.ajax()`, `htmx.find()`, `htmx.findAll()`, `htmx.process()`, `htmx.swap()`, `htmx.on()`, `htmx.onLoad()`, `htmx.trigger()`, `htmx.timeout()`.

### J. Upgrading & Syntax Audit CLI
To scan a codebase for legacy HTMX 2.x syntax or deprecated attributes:
```bash
npx htmx.org@latest upgrade-check -- ./path/to/project/root
```

---

## 3. Anti-Patterns to Actively Prevent
Reject and refactor the following patterns:

1. **Client-Side `fetch()` + JSON Rendering:**
   - *Anti-pattern:* Writing `fetch('/api/data').then(r => r.json())` and building HTML strings in JS.
   - *Fix:* Use `hx-get="/api/data"` and return a rendered `<article>`, `<ul>`, or `<table>` fragment from the endpoint.
2. **JS State Synchronization for UI Toggles/Tabs/Modals:**
   - *Anti-pattern:* Managing active tabs, accordions, or form steps in client-side JS state variables.
   - *Fix:* Use native `<details name="accordion-group">` for exclusive accordions, native `<dialog>` for modals, or server-driven hypermedia tabs (`https://four.htmx.org/patterns/tabs`).
3. **Client-Side Form Reset or Validation Hacks:**
   - *Anti-pattern:* Intercepting `submit` events in JS to validate fields and clear inputs.
   - *Fix:* Use native HTML5 validation attributes (`required`, `pattern`, `minlength`, `type="email"`), `hx-post` for server validation returning `422` HTML fragments via `hx-status:422`, and server-returned fresh form markup (or `hx-on::after:request="if(ctx.response?.status >= 200 && ctx.response?.status < 300) this.reset()"`).
4. **Over-using `hx-vals` with JS Expressions:**
   - *Anti-pattern:* Serializing state via `hx-vals="js:{...}"` when standard form controls work.
   - *Fix:* Wrap controls in a semantic `<form>` or use `<input type="hidden">`, `<button name="action" value="archive">`, and `hx-include`.

---

## 4. Firebase Cloud Functions + Hosting Hypermedia Pattern
When wiring HTMX v4 attributes to **Firebase Cloud Functions (v2 `onRequest`)**:

1. **Same-Origin Rewrites (`firebase.json`):**
   Map clean hypermedia routes in `firebase.json` so `hx-get`, `hx-post`, `hx-patch`, and `hx-delete` use relative URLs without CORS overhead:
   ```json
   {
     "hosting": {
       "public": "public",
       "rewrites": [
         { "source": "/api/**", "function": "api" }
       ]
     }
   }
   ```
2. **Endpoint Implementation Rules:**
   - Always set `Content-Type: text/html; charset=utf-8`.
   - Inspect HTMX v4 request headers:
     * `req.get("HX-Request")`: `"true"` when triggered by HTMX.
     * `req.get("HX-Request-Type")`: `"partial"` for targeted swaps, `"full"` for body-level swaps.
     * `req.get("HX-Source")`: `tag#id` of triggering element (e.g. `button#submit-btn`).
     * `req.get("HX-Target")`: `tag#id` of swap target.
   - When caching responses on Firebase Hosting CDN, always include `Vary: HX-Request, HX-Request-Type` so partial HTML fragments never overwrite full-page cache entries.
   - Return semantic HTTP status codes (`200` for normal swaps, `201` for created resources, `204` when no DOM update is wanted, `422` with inline error markup for validation failures).
   - Use response headers to control the client:
     * `HX-Trigger`: Dispatch custom events to browser (e.g. `res.set("HX-Trigger", JSON.stringify({ itemCreated: id }))`).
     * `HX-Reswap`: Override the swap strategy dynamically (e.g. `res.set("HX-Reswap", "innerHTML")`).
     * `HX-Retarget`: Retarget the swap to a different element.
     * `HX-Push-Url` / `HX-Replace-Url`: Manage history and browser URL without full navigation.

   ```typescript
   import { onRequest } from "firebase-functions/v2/https";

   export const handleUpdate = onRequest({ region: "europe-west1" }, async (req, res) => {
     res.set("Content-Type", "text/html; charset=utf-8");
     res.set("Vary", "HX-Request, HX-Request-Type");

     const title = (req.body?.title || "").trim();
     if (!title) {
       // HTMX v4 swaps 422 responses automatically; route via hx-status:422 on the form
       return res.status(422).send(`
         <p role="alert" class="field-error">Please provide a valid title.</p>
       `);
     }

     // Trigger client-side events via HX-Trigger
     res.set("HX-Trigger", JSON.stringify({ noteSaved: true }));

     return res.status(200).send(`
       <article id="note-123">
         <h3>${escapeHtml(title)}</h3>
       </article>
       <hx-partial hx-target="#status-badge" hx-swap="outerHTML">
         <span id="status-badge" class="badge-success">Saved</span>
       </hx-partial>
     `);
   });
   ```

---

## 5. Pre-Flight Checklist Before Generating Code
- [ ] Are all HTMX attributes valid **v4** syntax (`:inherited`, `hx-disable`, `hx-ignore`, `hx-status:CODE`, `<hx-partial>`, `innerMorph`/`outerMorph`/`outerSync`)?
- [ ] Are all lifecycle event names colon-separated (`htmx:before:request`, `htmx:after:swap`)?
- [ ] Could any proposed client-side JS be replaced by a semantic HTML element (`<dialog>`, `<details>`, `<form>`) or an HTMX v4 pattern (`https://four.htmx.org/patterns`)?
- [ ] Is the styling written in clean, decoupled **Vanilla CSS** using semantic selectors and custom properties?
- [ ] Do HTML partial endpoints (e.g., Firebase Cloud Functions) return `text/html; charset=utf-8` with proper status codes (`200`, `204`, `422`) and `Vary: HX-Request, HX-Request-Type` headers?
- [ ] For detailed edge cases, check the full specification in [`references/llms-full.txt`](references/llms-full.txt).
