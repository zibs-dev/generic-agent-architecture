---
name: mingming-childcare-domain
description: Use when Codex changes Ming Ming Management System behavior involving baby age, clothing sizes, clothing readiness, diapers, feeding/hygiene stock, medicines or vitamins, appointments, health-related reminders, expiry, or any childcare-domain rule. Prevent unsupported childcare or medical assumptions, require source-aware guidance, and keep parent confirmation in control of fit and clinical information.
---

# Ming Ming Childcare Domain

Treat this application as a household management tool, not a medical decision system.

## Evidence rule

When a childcare rule is not purely user-entered data:

1. Determine whether it is stable/common knowledge or requires current verification.
2. For medical/health rules, schedules, recommendations or safety claims, use authoritative current sources before encoding behavior.
3. Prefer Dutch official healthcare sources for Netherlands-specific schedules when applicable.
4. Record the source/version/date for any reference table that can change.
5. Do not convert a retailer heuristic into a clinical fact.

If evidence is ambiguous, make the behavior advisory/configurable rather than asserting certainty.

## Clothing sizes

- Treat numeric EU baby clothing sizes primarily as size/length labels, with age mappings only as approximate guidance.
- Never infer that a garment no longer fits solely from age.
- Use this precedence for displayed active size:
  1. parent-confirmed override,
  2. supported measurement-based guidance,
  3. age-based hint.
- A size transition may create a `review` or `prepare next size` alert.
- Only a parent action may mark clothing outgrown, donated, discarded, or archived.
- Show the reason behind guidance so parents can understand the recommendation.

## Clothing readiness

Compare next-size usable stock to parent-defined targets when targets exist.

Prefer messages like:

```text
Size 56 is expected soon.
You already have 8 usable items.
2 target items are below your desired minimum.
```

Avoid messages like:

```text
Ming Ming is one month old, therefore size 50 cannot be worn.
```

## Medicines, pills, vitamins and health supplies

The system may track:

- product name,
- quantity/unit,
- optional brand,
- optional batch/lot notes,
- purchase date,
- user-entered expiry date,
- storage/user notes,
- low-stock threshold.

Do **not** implement or generate:

- medication dosing advice,
- frequency recommendations,
- substitutions,
- diagnosis,
- treatment selection,
- inferred prescription schedules.

If a future feature reminds parents to administer medicine, it must reflect an explicitly user-entered or clinician-provided instruction and must not calculate a dose itself without a separately reviewed clinical design.

## Appointments

Appointments are user-entered household calendar records.

- Do not invent a required medical appointment schedule.
- Do not silently create vaccination/consultatiebureau appointments from assumptions.
- It is acceptable to later offer an explicitly sourced/imported official schedule, but keep it separable from user appointments and clearly identify its source.
- Reminder offsets are UX preferences, not medical guidance.

## Expiry

An expiry alert reports the stored date and asks the parent to review/replace the item. Do not infer product safety beyond the labeled/user-entered expiry information.

## Baby age

Derive age from date of birth. Handle calendar boundaries correctly. Never persist a mutable `age` field as source of truth.

## Privacy

Store only the health-related information required for the feature. Avoid turning appointment notes into a broad medical record system without an explicit product decision.
