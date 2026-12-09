---
name: premium-ui
description: Design system and quality bar for this repo's Next.js frontend — layout, tokens, components, states and page blueprints for a polished, premium SaaS look with Tailwind only. Use whenever building or changing anything in frontend/.
---

# Premium UI for TimeTrack

Target feel: a calm, precise internal SaaS tool (think Linear / Vercel dashboard). Neutral canvas,
crisp white surfaces, one accent colour, generous spacing, strong typography, and real numbers that
are easy to scan. Light theme only, done well.

Allowed: Tailwind, `next/font` (Inter), `lucide-react` icons, `clsx`. **No component library**
(no shadcn, MUI, Chakra…), no global state library, no animation library.

## Tokens
- Font: Inter via `next/font/google`, `font-feature-settings: "cv11", "ss01"`; numbers use `tabular-nums`.
- Canvas `bg-zinc-50`; surfaces `bg-white`; borders `border-zinc-200/80`; text `text-zinc-900`,
  secondary `text-zinc-500`, tertiary `text-zinc-400`.
- Accent: indigo (`indigo-600` buttons, `indigo-50` tints, focus `ring-indigo-500/30`).
- Status: OK `emerald`, WARNING `amber`, OVER `rose`. Always with a text label and a dot or icon,
  never colour alone.
- Radius: cards `rounded-2xl`, controls `rounded-lg`, pills `rounded-full`.
- Elevation: cards `shadow-[0_1px_2px_rgba(16,24,40,0.04)]`; hover `shadow-md` plus a 1px lift.
- Spacing: page padding `px-6 lg:px-10 py-8`, card padding `p-5` / `p-6`, 8-pt rhythm.
- Type scale: page title `text-2xl font-semibold tracking-tight`, section `text-sm font-semibold`,
  labels `text-xs font-medium uppercase tracking-wide text-zinc-500`, big numbers `text-3xl font-semibold`.
- Motion: `transition-all duration-150`; progress bars animate width; wrap motion in
  `motion-safe:`. Nothing bounces.

## Building blocks (own them in `src/components/ui/`, ~30–60 lines each)
`Button` (primary / secondary / ghost / danger, sizes, loading spinner, disabled) · `Card` ·
`Input` / `Select` / `Textarea` with label, hint and inline error · `Badge` / `StatusPill` ·
`Avatar` (initials on a colour derived from the name) + `AvatarStack` · `ProgressBar` (with a 90% tick
and an overflow state) · `Skeleton` · `EmptyState` (icon, title, one line, optional action) ·
`Toast` (tiny context + `useToast`, bottom-right, auto-dismiss) · `Modal` / `SlideOver` (focus trap,
Esc to close, scroll lock) · `StatCard`.

## App shell
- Left sidebar (`w-64`, white, right border): logo mark + "TimeTrack", nav (Dashboard, Assistant),
  and at the bottom the user's avatar, name, role pill and Sign out.
- Under `lg` the sidebar becomes a top bar with a menu button.
- A content header per page: breadcrumb, title, subtitle (month, scope), right-aligned actions.
- "Ask AI" is reachable from every page (sidebar item and a header button opening a SlideOver).

## Page blueprints
**Login**: split screen. Left: an indigo→violet gradient panel with the logo, a one-line value
proposition and three small feature bullets. Right: centred form card (email, password, show/hide
toggle, primary button with spinner, inline error). Below the form: "Demo accounts" chips that fill
the fields (admin, pm.a, member). Must work at 375 px (the gradient panel hides).

**Dashboard**: a row of 4 `StatCard`s: Projects, Hours this month, Near cap, Over cap (the last two
tinted amber / rose when > 0). A "Needs attention" strip lists WARNING/OVER projects first. Then a
responsive card grid (1 / 2 / 3 columns). Each project card: name, client, status pill, a big
`used / cap h` figure, ProgressBar, "x h left" or "Over by x h", manager avatar + name, AvatarStack of
members. The whole card links to the detail page. "New project" primary button when `can(me, "project.create")`.

**Project detail**: breadcrumb → title + status pill + client. A budget card with large numbers
(used, cap, remaining, % used), a ProgressBar, and a month selector (prev / next arrows + label).
Two columns: left is the time entries table (date, person with avatar, hours right-aligned
tabular, note truncated with title tooltip; sticky header; zebra-free, row hover); right is the Team
card (manager, members with avatars; "Change manager" (`project.assign_manager`) and "Add member" (`add_member.any`, or
`add_member.managed` + manages it) via a Modal with a searchable select). "Log time" primary button opens a SlideOver form (date default today,
hours with 0.25 step, note), shown only to project members; on success: toast + refresh.

**New project**: a focused single-column form card, max-w-xl; cap with an "h / month" suffix.

**Assistant** (SlideOver and `/assistant`): chat bubbles (user right indigo, assistant left white
with a border), a "Thinking…" typing indicator, suggestion chips when empty ("Hours on Project A
this month?", "Who manages Project B?", "Which projects are near their cap?"), a textarea that
auto-grows (Enter sends, Shift+Enter newline), a friendly message on 503 ("The assistant isn't
configured on this server").

## States (every data view has all four)
Loading → `Skeleton` shaped like the real content (not a spinner in the middle of the page).
Empty → `EmptyState` with a next step. Error → an inline alert with a Retry button.
Success → toasts for actions. 401 anywhere → redirect to `/login`.

## Accessibility
Every input has a `<label>`; icon-only buttons have `aria-label`; visible focus rings; dialogs trap
focus and close on Esc; colour contrast AA; the status pill text is readable without colour.

## Formatting
Hours: up to 2 decimals, trailing zeros trimmed, suffix " h" (`142.5 h`). Percent: whole number.
Dates: `Mon, 7 Dec` in tables, `December 2026` for months. Names: full name; avatars use initials.

## Done checklist
- [ ] `npm run build` and `npm run lint` pass with no warnings.
- [ ] Every page has loading, empty, error and success states.
- [ ] Looks right at 375 px and 1440 px.
- [ ] No hard-coded API host; only `/api/*` with `credentials: 'include'`.
- [ ] No token in localStorage; role-based hiding is UX only.
