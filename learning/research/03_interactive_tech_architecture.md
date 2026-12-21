# 03 · Interactive Tech Architecture for Learn

**Scope:** GATE Flow 2027 "Learn" (200 @200 micro-topics). Stack: React 18.3.1 · Vite 6.4.1 · TS 5.8 · Tailwind 3.4 · Radix/shadcn · react-router-dom 6.30 · KaTeX · zod · Vitest 3/jsdom 20. Sources: repo inspection; web search unavailable (HTTP 401).

## 0. Repo facts that constrain the design

- **Build:** one 5,659 KB JS entry + 95 KB CSS. `App.tsx` eagerly imports every page and `gateData.ts` statically imports `rawData.ts` (7.1 MB).
- **Deps:** no three, R3F/drei or framer-motion. Present: Radix Slider, KaTeX, zod, RTL + jest-dom (no `user-event`).
- **The 200:** 496 v4 micro-topics, 200 `in_top_200: true`, all with unique `id` (`mt_` + 16 hex, e.g. `mt_8b2f24b360eca51c`) and unique titles. 12 subjects, incl. **General Aptitude 33, Discrete Math 16, Engg Math 15** — not only core CS.
- **The id is already the mastery key** (`Roadmap.tsx:51` `getMtKey` → `gate2027_v4_mastered_mts`; MicroTopics rows carry it). `topic_packets.json` has unique `slug` but no `id` — emit it in `build_packets.py`.
- **Hosting/motion:** README says Vercel; no `vercel.json`, `404.html` or `_redirects`, `base: "/"`, no BrowserRouter `basename`. `index.css:184` already neutralises CSS motion under `prefers-reduced-motion`.

## 1. 3D: CSS 3D board, skip three.js

| Option | Cost (gzip) | Fit | Verdict |
|---|---|---|---|
| **CSS 3D** (`perspective`, `preserve-3d`, `translateZ`) | 0 deps, ~2–4 KB code | Real DOM, no WebGL; 4–8 planes are cheap | **Use** |
| three.js | ~160–180 KB (650–700 KB min) | Manual refs/rAF/cleanup; canvas needs a DOM mirror | No |
| R3F v8 + drei | ~250–400 KB | v8 = React 18 (v9 needs 19); pin matching drei | Only real 3D |
| framer-motion | ~35–50 KB | Not a 3D renderer; CSS transitions suffice | No |

Stage: `perspective: 1100–1400px`; inner board `preserve-3d`; cards at `translateZ(0–48px)` with ≤ 8° pointer tilt in one rAF. Put the dim/spotlight and `aria-hidden` cursor SVG in a sibling **overlay above the stage** (`pointer-events:none`), positioned from `getBoundingClientRect()` relative to the stage — already projected, and a sibling avoids `preserve-3d` stacking surprises. Animate only transform/opacity; `overflow:hidden`, `filter` or partial opacity on a 3D ancestor flattens it. Pause tilt on tab hide; disable for coarse pointers and reduced motion; ship a flat fallback. Test Safari/iOS: low-angle text blurs and hit targets drift. Use three/R3F only for camera orbit, lighting, meshes/shaders or >12 animated planes — none of these boards needs that.

## 2. 2D: inline SVG + React state, no new dependency

| Need | Choice |
|---|---|
| Step-through diagram, highlighted nodes | Inline SVG + state; `<title>`/`<desc>` and DOM legend |
| Slider + formula | native `<input type="range">` or Radix Slider; KaTeX; `<output>` + `aria-valuetext` |
| BFS/DFS stepper | SVG + pure reducer `{visited, frontier, queue/stack, current}`; visuals = f(step) |
| Truth table | HTML table + checkboxes; derive rows |
| Probability tree | SVG or nested flex list — not Recharts |

No canvas (loses DOM a11y/jsdom tests; only for >500 primitives or dense plots), no framer-motion, no graph/state library, no Recharts for annotated diagrams. Because 200 bespoke simulations are unmaintainable, ship **~6–8 JSON-configured board archetypes** (array, graph/tree, memory-layers, truth-table, calculator, probability-tree, matrix, lazy `custom`). Shared SVG kit budget ~6–8 KB gz.

## 3. Guided-tour engine: thin, data-driven, manual-first

```ts
type TourStep = { id: string; title: string; say: string;
  focus?: string;        // data-tour-id the cursor points at
  highlight?: string[] }; // data-tour-id to outline
type Props = { steps: TourStep[]; label: string; autoPlayMs?: number; // opt-in
  onComplete?: () => void;
  children: (c: { step: TourStep; index: number; total: number }) => ReactNode };
```

`<GuidedTour steps={lesson.steps} label={lesson.title} onComplete={markComplete}>{({ step }) => <BfsBoard activeStep={step.id} />}</GuidedTour>`. Board visuals derive from `step.id`; free-play pauses the tour. The engine (~250 LOC, no dependency) owns `index`, playing, measurement and ARIA. Resolve targets via `querySelectorAll('[data-tour-id]')` + dataset compare, not CSS selectors or `CSS.escape` (absent in jsdom 20); a missing target just hides the spotlight.

- **Motion:** cursor `translate3d` + 350–450 ms transition; spotlight via CSS vars; re-measure in `useLayoutEffect`, `ResizeObserver`, resize. Hide cursor on coarse pointers; keep outline + dim.
- **A11y:** one `aria-live="polite"` narrative ("Step 3 of 7: …"), never on the board; don't move focus per step. Root `aria-roledescription="guided tour"`; ←/→ only when focus is inside the tour and not in input/textarea/select/contenteditable (slider arrows must still work). Native buttons, visible focus, ≥ 44 px targets.
- **No time pressure:** autoplay off by default; when opted in (~7 s), pause on `visibilitychange` and any board interaction, stop at interactive checkpoints, Pause always visible.
- **Reduced motion:** `usePrefersReducedMotion()` (matchMedia + change listener) is required — CSS cannot stop JS autoplay/cursor: disable autoplay/tilt, jump cursor, keep a static highlight. `src/test/setup.ts` stubs matchMedia to `false`; override in tests.
- **Mobile:** DOM order board → explanation → controls; desktop grid is board-left/explanation-right; sticky bottom controls.

## 4. Persistence: one versioned `gate2027_v4_learn` document

```ts
type LearnStoreV1 = { schemaVersion: 1; updatedAt: string;
  lessons: Record<string /* mt_ id */, { status: "seen"|"completed"; lastStep: number;
    firstSeenAt: string; lastSeenAt: string; completedAt?: string }>;
  quizzes: Record<string, { attempts: { at: string; correct: number; total: number }[]; bestPct: number }>;
  streak: { current: number; longest: number; lastActiveLocalDate: string | null } };
```

- No key collision: existing keys are `gate2027_v4_*`, `gate_study_progress`, `gate_bookmarks`; nothing enumerates storage. **One writer per key:** keep the Learn streak here, not in `gate2027_v4_streak` (owned by `useAdaptiveSchedule`); never auto-write `mastered_mts`. Use local `YYYY-MM-DD` (existing `useProgress` UTC `toISOString()` is wrong for IST evenings): same day no-op, +1 day increments, gap → 1; track `longest`.
- **Migration:** try/catch parse → zod validate → sequential `migrations[schemaVersion]`; corrupt → best-effort backup `…_learn_corrupt_<epoch>` then defaults; newer version → don't overwrite. Never prune unknown lesson ids; count only known ones in the UI. Cap attempts at 5.
- Wrap storage access (private mode/quota throws); debounce ~300 ms; flush on `pagehide`; `storage` events → last-write-wins by `updatedAt`, no write loop. Stays < 100 KB.

## 5. Routing, deep links, static hosting

Lazy `Learn`/`LearnTopic`; routes `/learn` and `/learn/:topicId` before `path="*"`; one `<Suspense>` inside `MainLayout` so chrome stays mounted. `MainLayout.titleByPath` is exact-match: add `"/learn"` and a `startsWith("/learn/")` branch; add Learn to `AppSidebar.mainNavItems`.

- **Canonical URL:** `/learn/<mt id>`; packet `slug` is an alias (resolve + `replaceState`). Unknown id → in-page "Topic not found" + link to `/learn`, no redirect loop.
- **Deep links:** MicroTopics → `<Link>` when `m.in_top_200` (`<Button asChild><Link>` keeps anchor semantics; checking the flag avoids importing the manifest into the eager chunk). Roadmap rows already compute `key = getMtKey(m, idx)`; add `/learn/${key}` beside Practice.
- **SPA fallback:** existing routes already depend on it — verify a hard refresh of `/roadmap` first. If broken, fix for all routes: Vercel `vercel.json` rewrite `{ "source": "/learn/:path*", "destination": "/index.html" }` plus other app paths, never `/assets/*.js`. GitHub Pages: postbuild copy `dist/index.html` → `dist/404.html`, and set `base` + `<BrowserRouter basename={import.meta.env.BASE_URL}>` for subpaths (favicon/assets assume root today). Don't use HashRouter. After deploy: `/learn/<id>` → 200 HTML, `/assets/<entry>.js` → 200 JS.

## 6. Code splitting

Main-bundle change = two lazy routes + links: **≤ 1–2 KB gz**. Never import Learn pages/data from anything reachable by `App`.

- `Learn.tsx` imports only a generated manifest (`id`, `slug`, `title`, `subject`, `topic`, `rank`, `minutes`; ~15–30 KB raw for 200). **No `@/data/gateData` in Learn** — it drags in the 7.1 MB `rawData.ts`.
- Lessons: `topics/<id>.json` via `import.meta.glob('./topics/*.json')` → one lazy chunk per topic; prefetch neighbours on hover/idle. Group by subject (12 chunks) if 200 files feels excessive.
- No new runtime dependency; `package.json` unchanged. CI budget: entry delta ≤ ~10 KB gz, lazy chunks present, no lesson JSON inlined. Lazy-loading existing pages is the real fix for the 5.8 MB entry — a separate follow-up.

## 7. Testing (Vitest 3 + jsdom 20 + RTL 16)

jsdom has no layout (rects = 0) or `ResizeObserver`; stub it and assert pure logic/classes, not transforms. No `user-event`: add it or use `fireEvent`.

| Area | Assert |
|---|---|
| Schema | zod: 200 lessons, 3–8 steps, unique step ids, non-empty text, quiz answer valid |
| Coverage | manifest ids set-equal `getTop200MicroTopics().map(m => m.id)`; 200 unique ids/slugs; every topic ↔ lesson; same check in generator |
| Progress | seen/complete once; best score only rises; streak same-day/+1/gap/local rollover; v0→v1; corrupt/newer → safe defaults, no throw; unknown ids preserved |
| GuidedTour | ←/→ clamp, ignored in inputs/sliders; live text; prev disabled; autoplay off by default; fake-timer pause on hide/interaction, stop at end; `onComplete` once; missing focus safe; reduced motion disables autoplay |
| Routing | `/learn/<id>` → lesson; unknown → not-found; MicroTopics/Roadmap links only when a lesson exists |
| Build | entry delta budget; expected lazy chunks exist |

## 8. Final architecture decision

| Layer | Decision | Why |
|---|---|---|
| 3D board | **CSS 3D** stage + layered cards, pointer tilt ≤ 8°, sibling overlay spotlight | 0 deps, DOM a11y, cheap on phones; reject three/R3F/drei/framer |
| 2D interactives | Inline **SVG + React state**; reducer traversals; native/Radix slider; KaTeX | Accessible, crisp, testable; no canvas, no Recharts-in-Learn |
| Board coverage | ~6–8 JSON-configured archetypes + lazy custom boards | 200 bespoke components unmaintainable |
| Guided tour | In-house `GuidedTour` (~250 LOC): steps[], render-prop board, aria-live, opt-in autoplay | Control of a11y/motion/mobile; no tour library |
| Motion | CSS transitions + tiny rAF; JS `usePrefersReducedMotion` | WCAG 2.3.3; nothing moves under reduced motion |
| Content | 200 zod-validated JSON docs; compact manifest; per-topic lazy chunks; canonical `mt_` id + slug alias | Entry stays flat; loads only on `/learn` |
| Persistence | Single `gate2027_v4_learn` doc; `schemaVersion`, zod, migrations, backup; own streak; local dates | No collision; safe evolution |
| Routing | `BrowserRouter` + lazy `/learn`, `/learn/:topicId`; `<Link>` from MicroTopics/Roadmap | Same URL model; ids shared with mastery |
| Hosting | Verify fallback; scoped Vercel rewrite; `dist/404.html`; env `base`/`basename` for GH Pages | Deep links survive refresh |
| Testing | Vitest + RTL: schema, coverage, reducer, engine, routing, build budget | Catches coverage + persistence failures |
| Not adding | three, R3F/drei, framer-motion, canvas, Recharts-in-Learn, tour/state library | No runtime dependency |

## 9. Top risks

| Risk | Mitigation |
|---|---|
| **CSS 3D/Safari quirks** — flattening, blurry text, drifting hit targets/spotlight | One 3D wrapper; no filter/overflow ancestors; modest Z/angles; sibling overlay; `ResizeObserver`; Safari iOS + Firefox checks; flat fallback; 3D never carries meaning alone |
| **Main-bundle creep** — one eager Learn/manifest/gateData import regresses the 5.8 MB entry | Lazy routes + lesson JSON; no gateData in Learn; CI entry budget; review `App.tsx` diff |
| **Coverage/id drift** — packets lack `id`; slugs, ranks, titles change | Canonical `mt_` id, slug alias; emit `id` in packets; manifest + coverage test against v4 |
| **A11y / reduced motion** — autoplay pressure, live-region spam, arrow hijack, JS bypassing CSS | Opt-in autoplay; JS matchMedia; input guards; one polite live region; tests + manual screen-reader pass |
| **localStorage loss/collision/cross-tab** | Separate key; schemaVersion + zod + migrations; backup-then-reset; preserve unknown; single writer; storage sync; try/catch; local dates |
| **Deep links 404 on refresh** — host fallback, GH Pages subpath | Verify live host; scoped rewrite; postbuild 404.html; env base+basename; curl `/learn/<id>` and assets after deploy |
| **200 bespoke lessons** — scope/quality explosion | Archetypes + data-driven steps; pilot 5 topics end-to-end; validator; custom boards limited |
| **Implementation blind spots** — dynamic Tailwind classes purged; jsdom passes while the spotlight is broken | Static class maps/CSS vars; verify production build; pure measurement/state tests; manual checks at 320/768/1280 + iOS; no transform snapshots |
