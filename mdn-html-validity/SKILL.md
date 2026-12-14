---
name: mdn-html-validity
description: >
  Static sanity checker for HTML markup validity, CSS hazards, static ARIA/accessibility,
  and MDN Baseline browser compatibility. Trigger when asked to validate, lint, or
  sanity-check HTML/CSS/ARIA markup, verify MDN element/attribute/role rules, or check
  Baseline compatibility—or as a final static verification pass after writing markup/CSS.
  Does NOT replace modern-web-guidance (which runs first for choosing modern patterns and
  fallbacks), htmx-v4 (hypermedia attributes/partials), or a11y-debugging (live browser audits).
---

# MDN HTML, CSS, ARIA & Baseline Validity Skill

Run fast, deterministic static sanity checks against **MDN Web Docs** specifications for HTML elements, attributes, content models, WAI-ARIA roles/states, CSS validity/hazards, and **Baseline** browser compatibility.

## Coordination & Boundaries (Do Not Interfere)

- **`modern-web-guidance` runs FIRST:** Never block or override `modern-web-guidance`. Let it choose modern HTML/CSS patterns and fallback strategies upfront; run `mdn-html-validity` afterward to verify the resulting markup, ARIA, CSS, and Baseline annotations. Never flag valid modern attributes recommended by `modern-web-guidance` (`popover`, `popovertarget`, `interestfor`, `command`, `commandfor`, `closedby`, `inert`, `fetchpriority`, `loading`, `decoding`, `shadowrootmode`, `<search>`, `<details name="...">`).
- **`htmx-v4` (and `htmx`) compatibility:** Treat partial templates without `<!DOCTYPE html>` / `<html>` as valid **HTML fragments**. Allow `<hx-partial>`, `<template hx-type="partial">`, `hx-*` / `data-hx-*` attributes, and HTMX v4 colon modifiers (`:inherited`, `:append`, `hx-status:*`, `hx-on:*`, `hx-on::*`) without false positives—while still validating the standard HTML, ARIA, and CSS *inside* fragments.
- **`classless-css` compatibility:** Do not enforce CSS authoring style (classless vs classes). Only flag invalid syntax, accessibility hazards, deprecated properties, and Baseline compatibility notes.
- **`a11y-debugging` compatibility:** This skill covers **static source checks** only. Use `a11y-debugging` (Chrome DevTools MCP) for live runtime audits (Lighthouse, computed color contrast, focus traps, live accessibility tree).

---

## Workflow

### 1. Run the Automated Static Sanity Check

Execute the bundled zero-dependency checker ([scripts/sanity_check.py](./scripts/sanity_check.py)) against a file or directory:

```bash
python3 scripts/sanity_check.py <path-or-directory>
```

Useful flags:
- `--fragment` — Force HTML fragment mode (skips full-document checks like `<!DOCTYPE>`, `<html lang>`, `<title>`, and cross-file IDREF checks). Auto-detected when omitted.
- `--strict` — Exit non-zero on warnings as well as errors (default: non-zero on errors only).
- `--json` — Emit machine-readable JSON findings.

### 2. Interpret Findings by Severity

| Severity | Meaning | Action |
| :--- | :--- | :--- |
| **`ERROR`** | Spec violation or broken markup/ARIA (obsolete tag, illegal nesting, invalid/abstract ARIA role, missing `<img alt>`, duplicate `id`, malformed CSS braces). | Fix before finishing. |
| **`WARN`** | Likely a11y, semantics, or HTMX+HTML bug (e.g., unlabelled form input, empty icon button, skipped heading level, `<button hx-delete>` inside `<form>` missing `type="button"`, `outline: none` without focus alternative). | Fix unless intentional and verified. |
| **`INFO` (`baseline`)** | Uses a CSS/HTML feature that is **Baseline Newly Available** or **Limited Availability**. | Verify fallback / progressive enhancement matches `modern-web-guidance` or the project's browser support policy. Do **not** remove a valid modern feature solely because of an `INFO` notice. |

### 3. Verify Edge Cases Against Authoritative MDN References

When a rule or attribute is ambiguous, check MDN directly:
- **HTML Elements & Permitted Content:** `https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/<element>`
- **HTML Attributes (Global & Element-Specific):** `https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes` and `.../Global_attributes`
- **WAI-ARIA Roles & Attributes:** `https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles` and `.../Attributes`
- **CSS Reference & Properties:** `https://developer.mozilla.org/en-US/docs/Web/CSS/Reference`
- **Baseline Compatibility Definitions:** `https://developer.mozilla.org/en-US/docs/Glossary/Baseline/Compatibility`

---

## Baseline Compatibility Policy

Align with MDN Baseline and `modern-web-guidance`:
1. **Widely Available** (30+ months across Chrome, Edge, Firefox, Safari): Safe to use without fallbacks.
2. **Newly Available** (supported in latest stable versions of all core browsers): Safe as progressive enhancement or with a lightweight fallback / `@supports` guard unless the project targets only latest browsers.
3. **Limited Availability** (missing in at least one core browser): Must degrade gracefully, use `@supports` / feature detection, or include the fallback recommended by `modern-web-guidance` (unless a custom browser policy permits it).
4. **Deprecated / Obsolete**: Replace with the modern MDN standard equivalent.

---

## Manual Sanity Checklist (Beyond Static Script)

After running `scripts/sanity_check.py`, quickly verify what static parsing cannot prove:
- [ ] **Permitted content & semantics:** Native elements (`<button>`, `<a>`, `<dialog>`, `<details>`, `<search>`, `<form>`, `<fieldset>`/`<legend>`, `<figure>`/`<figcaption>`) are used instead of clickable `<div>`/`<span>` wrappers.
- [ ] **First Rule of ARIA:** No ARIA role/attribute is added where a native HTML element already provides the same semantics and keyboard behavior.
- [ ] **Accessible names & live regions:** Icon-only buttons have `aria-label` or visually hidden text; dynamic HTMX error/toast regions use `role="alert"` or `role="status"` / `aria-live="polite"`.
- [ ] **Focus & motion:** Focus styles remain visible on `:focus-visible`, and non-trivial animations respect `@media (prefers-reduced-motion: reduce)`.
- [ ] **HTMX fragment context:** Returned fragments are valid inside their swap target's content model (e.g., `<tr>` rows swap into `<tbody>`, `<li>` items swap into `<ul>`/`<ol>`).
- [ ] **Optional deep validator:** For full W3C/WHATWG schema validation on complex HTML, `npx -y html-validate <files>` can be run with custom rules allowing `hx-*` attributes and `<hx-partial>`.
