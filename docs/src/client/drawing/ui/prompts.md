---
title: Drawing — UI Prompts
subtitle: Confirmation dialogs
---

# UI — Prompts

```js
const result = await pjb.ui.prompt.confirm({
  message: "Allow this action?",
  remember_option: false,
  timeout_ms: 10000
});
// result: { accepted, remember, timed_out }
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `message` | string | "" | Prompt body |
| `title` | string | "" | Prompt title |
| `remember_option` | boolean | false | Show a "don't ask again" checkbox |
| `timeout_ms` | number | 30000 | Seconds to wait (clamped to 30s) |

The client clamps prompt waits to 30 seconds. Test mode auto-accepts without a UI.
