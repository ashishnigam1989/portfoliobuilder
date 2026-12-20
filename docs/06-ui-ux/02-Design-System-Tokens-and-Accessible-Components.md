# Phase 6: Design Tokens and Accessible Components

**Document ID:** `DOC-P6-02`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`04-JSONB-Contracts-and-Schema-Evolution.md`](../04-database-design/04-JSONB-Contracts-and-Schema-Evolution.md), [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md)

---

## 1. Purpose

This document specifies two separate token layers and the behavior contracts for accessible components:

1. **Studio and marketing chrome tokens:** semantic roles for the authenticated product UI and the APP-host marketing pages.
2. **Portfolio and resume presentation tokens:** `ThemeTokensPayloadV1` and per-template `theme_token_schema` (`DOC-P4-04` Sec. 3.3), rendered by first-party RSC templates (`OQ-TPL-02` remains `Open`; the proposed seam is schema plus first-party components, with zero user-supplied scripts).

Concrete brand hex values, the component primitive library, the first-run color mode, and decorative motion are `Open` (`OQ-UX-01`..`OQ-UX-04`). Phase 8 may bind any library that satisfies the behavior contracts below.

---

## 2. Open UX Questions (Zero Silent Closures)

These items are registered as `Open` in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) Sec. 23.13. This specification defines slots and floors. It does not answer them.

| ID | Question kept `Open` | What Phase 6 still specifies |
|---|---|---|
| `OQ-UX-01` | Locked studio and marketing visual brand (wordmark, accent, type pairing) after `OQ-PROD-01` confirms the product name. | Semantic token names and contrast floors. Sample values in examples are illustrative and labeled non-normative. |
| `OQ-UX-02` | Which accessible headless component library Phase 8 binds (for example React Aria, Radix, or Base UI). | Keyboard, name, role, state, and focus behavior for each component. |
| `OQ-UX-03` | Default studio color mode (`LIGHT`, `DARK`, `SYSTEM`) and density (`COMFORTABLE`, `COMPACT`) for a first-run user. | Both modes and both densities are user-selectable and persisted as a user preference once a default is chosen. |
| `OQ-UX-04` | Which decorative motion and illustration treatments ship on public templates beyond the accessibility floor. | `prefers-reduced-motion` support is required. Essential state changes remain visible without motion. |

Related product questions stay `Open` and are not folded into `OQ-UX-*`:

| ID | UI seam |
|---|---|
| `OQ-TPL-01` | Template gallery renders the catalog payload. The spec does not set an MVP template count or drop a persona category. |
| `OQ-TPL-03` | Theme UI exposes only tokens present in `theme_token_schema`. It does not add raw CSS or custom spacing controls. |
| `OQ-RES-02` | Resume layout picker renders `template_kind = RESUME` rows. Layout count stays unset. |
| `OQ-PROD-04` | English chrome. Unicode names, flexible phone strings, and `YYYY-MM` dates. No second locale bundle is specified. |

---

## 3. Studio Semantic Tokens (`Proposed` Slots)

Tokens are CSS custom properties on `[data-studio-theme]` with values supplied per color mode. Phase 6 names the roles. Hex assignments wait for `OQ-UX-01`.

| Token | Role | Contrast floor against its pair |
|---|---|---|
| `--studio-bg` | App background | - |
| `--studio-surface` | Cards, panels | - |
| `--studio-surface-raised` | Dialogs, menus | - |
| `--studio-border` | 1px separators | `3:1` against `--studio-bg` (non-text UI, WCAG 2.1 1.4.11) |
| `--studio-fg` | Body text | `4.5:1` against `--studio-surface` |
| `--studio-fg-muted` | Secondary text that is still informative | `4.5:1` against `--studio-surface` |
| `--studio-accent` | Primary button fill and focus ring | `4.5:1` for accent text on surface; `3:1` for accent UI parts |
| `--studio-accent-fg` | Text on the accent fill | `4.5:1` |
| `--studio-danger` | Destructive text and borders | `4.5:1` for text |
| `--studio-danger-fg` | Text on a danger fill | `4.5:1` |
| `--studio-warning` | Pending and caution | Paired with an icon and a text label |
| `--studio-success` | Saved and verified | Paired with a text label |
| `--studio-focus` | `focus-visible` ring, 2px plus 2px offset | `3:1` against adjacent colors |
| `--studio-diff-remove` | Current text background in a diff | Text on it stays `4.5:1` |
| `--studio-diff-add` | Suggested text background in a diff | Text on it stays `4.5:1` |
| `--studio-font-sans` | Studio UI type | Set when `OQ-UX-01` closes |
| `--studio-font-mono` | DNS records, ids, code | Set when `OQ-UX-01` closes |
| `--studio-space-1` .. `--studio-space-8` | 4, 8, 12, 16, 24, 32, 48, 64 px | Scale is `Proposed` and independent of brand |
| `--studio-radius-sm` | 4px controls | `Proposed` |
| `--studio-radius-md` | 8px surfaces | `Proposed` |
| `--studio-density` | `comfortable` (40px controls) or `compact` (32px controls) | Touch targets stay at least 24 by 24 CSS pixels; primary actions target 44 by 44 on viewports under `768px` |

`COMPACT` density shrinks vertical padding. It does not shrink body text below `16px` on form fields, and it does not remove the focus ring.

Color mode switches by setting `data-studio-theme="light|dark"` on the studio root. `SYSTEM` follows `prefers-color-scheme` until the user picks a mode (`OQ-UX-03`). Public portfolio color mode is the portfolio's own `ThemeTokensPayloadV1.color_mode`, not the studio preference.

Forced-colors mode (`forced-colors: active`) uses system colors for text, borders, and the focus ring. Status is still exposed with text.

---

## 4. Portfolio Theme Tokens (`ThemeTokensPayloadV1`)

The theme panel (`SCR-PRT-05`) edits only this payload (`DOC-P4-04` Sec. 3.3):

| Field | Control | Rule |
|---|---|---|
| `palette_preset_id` | Radio cards whose labels and swatches come from `theme_token_schema.allowed_palettes` | Unknown ids are not offered. |
| `accent_hex` | Optional hex field, shown when the schema allows an accent override | Client previews contrast. Save still depends on server `422 THEME_CONTRAST_VIOLATION` (`DOC-P5-01`). Minimum `4.5:1` against the preset background. |
| `heading_font_id`, `body_font_id` | Selects limited to schema font ids | Fonts are first-party files. The UI does not accept an uploaded font or a remote CSS URL. |
| `density` | `COMPACT`, `COMFORTABLE`, `SPACIOUS` | Section spacing inside the public template only. |
| `color_mode` | `LIGHT`, `DARK`, `SYSTEM` | `SYSTEM` follows the visitor's `prefers-color-scheme` at render time. |

`OQ-TPL-03` remains `Open`. The panel does not expose per-side padding, custom CSS, or per-section color. If a future decision adds tokens, they arrive as new optional fields on `ThemeTokensPayloadV1` and new schema entries.

Starter persona categories the gallery can filter, when the catalog includes them (`OQ-TPL-01` `Open`): `Student & Fresher`, `Software Developer`, `Product & Visual Designer`, `Working Professional & Executive`, `Freelancer & Agency`, `Consultant & Advisor`, `Business Owner / Founder`, `Minimal General` (`DOC-P2-04` Sec. 3.1). Filters with zero templates are hidden. The spec does not require a minimum count per category.

Standard section slots the canvas understands: `HERO`, `SUMMARY`, `EXPERIENCE`, `PROJECTS`, `SKILLS`, `EDUCATION`, `CERTIFICATIONS`, `PUBLICATIONS`, `ACHIEVEMENTS`, `SERVICES`, `TESTIMONIALS`, `CUSTOM`, `CONTACT`. A template's `slot_schema.supported_slots` decides what is visible. Unsupported slots surface as `unmapped_slot_warnings` on template switch (`DOC-P6-05`).

---

## 5. Breakpoints, Type, and Zoom

| Name | Min width | Layout consequence |
|---|---|---|
| `xs` | `320px` | Required minimum (`NFR-A11Y-02`). Single column. No horizontal scroll on studio forms or public templates at `320px` and `200%` zoom. |
| `sm` | `480px` | Form rows may sit side by side when each field stays at least `16rem`. |
| `md` | `768px` | Tablet. Preview frames for portfolio (`desktop`, `tablet`, `mobile`) become available. |
| `lg` | `1024px` | Studio split panes: section rail plus editor, current plus suggestion. |
| `xl` | `1280px` | Portfolio canvas plus live preview. |
| `2xl` | `1440px` | Max content width `72rem` for reading columns. Public templates may use a wider gallery only inside their own schema. |

Studio body text is `16px` with line height `1.5`. Headings use a single scale (`1.25rem`, `1.5rem`, `1.875rem`). Public template type sizes come from the template, with a floor of `16px` for body copy. `YYYY-MM` values render as `MMM YYYY` in English until `OQ-PROD-04` selects more locales. The stored value stays `YYYY-MM`.

---

## 6. Component Behavior Contracts

Phase 8 implements these behaviors. The library binding is `OQ-UX-02`.

Every interactive component implements: default, hover (pointer only), `focus-visible`, active, disabled, and, where a request is in flight, busy. Busy controls set `aria-busy="true"`, keep their accessible name, and ignore double submits. Disabled controls remain in the accessibility tree when they explain a permission or entitlement lock, with `aria-disabled="true"` and a reason in the description.

| Component | Required behavior |
|---|---|
| `Button` | `type="button"` unless it submits a form. Primary, secondary, quiet, and danger variants. Danger actions that delete or unpublish open a confirm dialog named by the object. |
| `IconButton` | `aria-label` required. Tooltip text matches the label and is not the only name. |
| `TextField` | Visible `<label>`, `aria-invalid`, and `aria-describedby` pointing at the error. Errors use the API field path. |
| `MonthField` | Input pattern for `YYYY-MM`, with a label such as "Start date". Rejects an end month before the start month before submit, matching `YearMonthRangeRule`. |
| `Select` and `Combobox` | Listbox or combobox pattern. Type-ahead. Selected value exposed in the control name. |
| `Checkbox` and `Switch` | The label is the accessible name. Switch is only for immediate settings, not for form sections that need an explicit save. |
| `RichTextEditor` | Edits `RichTextDocV1` nodes: `doc`, `paragraph`, `bulletList`, `listItem`, `bold`, `italic`, `link`. Links allow `https://`, `http://`, and `mailto:` only. Paste of HTML is converted to those nodes or dropped. The editor exposes a toolbar with button names and a shortcut list in help text. |
| `Dialog` | `role="dialog"`, `aria-modal="true"`, labelled by a heading. Focus moves inside on open and returns to the invoker on close. Escape closes when no destructive draft would be lost; otherwise it asks first. |
| `Drawer` | Same focus rules as a dialog. Used for mobile nav and for the narrow-viewport AI review. |
| `Tabs` | Manual activation, arrow keys, `aria-selected`. The panel is labelled by the tab. |
| `ReorderList` | Keyboard: Space picks up, arrows move, Space drops, Escape cancels. Announces "Moved to position 2 of 5". Pointer drag is an extra, not the only method. Calls `PUT .../reorder` after drop. |
| `DiffView` | See `DOC-P6-04`. Two regions named "Current saved text" and "Suggested text". |
| `StatusBadge` | Text plus icon. Status color is supplementary. |
| `FileDropzone` | Button plus drag. Announces file name and rejection reason (`MIME`, size, magic-byte failure from the API). |
| `Toast` | `role="status"` for success and `role="alert"` for errors. Messages persist at least five seconds unless dismissed, and errors also stay inline on the field. |
| `Stepper` | Used by onboarding and the DNS wizard. Current step has `aria-current="step"`. Completed steps are links back when the flow allows it. |

Empty, loading, and error states are part of each screen, not a generic full-page spinner. Loading uses skeletons that reserve the same layout to limit shift (`CLS` target on public pages is in `NFR-PERF-01`).

---

## 7. WCAG 2.1 AA Checklist (`NFR-A11Y-01`)

Phase 10 verifies this list on the studio, the AI review surface, and every first-party public template. Phase 6 makes the list the acceptance contract.

| Item | Requirement |
|---|---|
| 1.1.1 Non-text | Avatar, project media, and OG images have names from the user-supplied alt or a generated "Photo of {displayName}" that the user can edit. Decorative icons are `aria-hidden`. |
| 1.3.1 Info and relationships | Section rails, definition lists for DNS records, and diff columns use headings, lists, and labels. |
| 1.3.2 Meaningful sequence | DOM order matches the visual order at all breakpoints. |
| 1.4.3 Contrast | Body text `4.5:1`. Large text `3:1`. Diff backgrounds included. |
| 1.4.4 Resize | Usable at `200%` zoom at `1280px` width without two-dimensional scrolling of the editor. |
| 1.4.10 Reflow | Usable at `320px` CSS width. |
| 1.4.11 Non-text contrast | Borders, focus rings, and input outlines `3:1`. |
| 1.4.12 Text spacing | No clipping when line height, letter spacing, and word spacing are increased per the WCAG spacing override. |
| 1.4.13 Content on hover | Tooltips are dismissible, hoverable, and persistent until blur or Escape. |
| 2.1.1 Keyboard | Every action in the profile editor, AI review, template switch, DNS wizard, resume curation, and checkout handoff works from the keyboard. |
| 2.1.2 No trap | Focus is trapped only inside open dialogs and returns on close. |
| 2.4.1 Bypass | Skip link in studio, org, admin, and public templates. |
| 2.4.3 Focus order | After save, focus moves to the status message. After a dialog closes, focus returns to the invoker. |
| 2.4.7 Focus visible | `:focus-visible` ring uses `--studio-focus` or the template equivalent. |
| 2.5.3 Label in name | Visible button text is contained in the accessible name. |
| 3.2.2 On input | Changing a select does not publish, approve, or navigate away. |
| 3.3.1 Error identification | Errors name the field in text. |
| 3.3.2 Labels | Every input has a visible label. Placeholder text is not the label. |
| 3.3.4 Error prevention | Publish, unpublish, domain removal, account deletion, approve, and checkout confirm the object and the consequence. |
| 4.1.2 Name, role, value | Custom controls expose role and state. `aria-expanded` on menus and disclosure panels. |
| 4.1.3 Status messages | Save, suggestion ready, DNS status, and export completion use live regions. |
| 2.3.3 Animation | `prefers-reduced-motion: reduce` disables non-essential transitions (`OQ-UX-04` does not waive this floor). |

Public templates additionally keep a single `h1` (the person's name), a logical heading outline per visible section, and visible `:focus-visible` styles on links. Skill bars, icon-only contact links, and text baked into images are outside the template contract (`FR-RES-02` for resumes; the same rule keeps public portfolios machine-readable).

---

## 8. Content Writing Rules for Chrome

1. Buttons use verbs: "Save experience", "Approve suggestion", "Verify DNS", "Publish portfolio".
2. Destructive buttons name the object: "Remove domain www.example.com".
3. Empty states say what is missing and the next action.
4. Entitlement locks say which capability is off and link to billing. They do not invent a price.
5. AI coaching copy is visually and programmatically separate from text that can be saved (`DOC-P6-04`).
6. The product name in chrome is a runtime string until `OQ-PROD-01` and `OQ-UX-01` close.
