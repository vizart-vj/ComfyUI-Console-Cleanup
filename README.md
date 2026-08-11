# ComfyUI Console Cleanup

A lightweight ComfyUI extension for hiding repetitive backend console noise without disabling the work that produces it.

The default configuration hides **ComfyUI-Manager / ComfyRegistry `FETCH` progress spam** while keeping warnings, errors, model-loading logs, sampler output, and other useful diagnostics visible.

## Interface

![Console Cleanup sidebar](assets/console-cleanup-ui.png)

The sidebar lets you toggle individual filters, add custom regex rules, reset defaults, and inspect how many console entries were filtered during the current run.

## Features

- Hides `FETCH ComfyRegistry Data: X/Y` progress by default.
- Handles split `stdout` / `stderr` writes so filtered lines do not leave empty blank-line artifacts behind.
- Optional filters for Manager fetch-source lines, cache/status chatter, registry connectivity chatter, and consecutive duplicate lines.
- Custom regex filters, one pattern per line.
- Sidebar UI for changing filters while ComfyUI is running.
- Does **not** disable ComfyUI-Manager networking, registry updates, or cache refreshes.
- No ComfyUI core-file modifications.

## Install

Clone or extract the repository into:

```text
ComfyUI/custom_nodes/ComfyUI-Console-Cleanup/
```

Restart ComfyUI.

On startup you should see:

```text
[Console Cleanup] active; ComfyRegistry progress hidden by default.
```

Open the **Console Cleanup** sidebar tab to change filters.

## Default behavior

The extension is intentionally conservative. By default it targets the noisy ComfyRegistry progress output rather than hiding broad classes of logs.

If you are debugging a problem, you can disable the master filter instantly from the sidebar.

## Custom filters

The sidebar accepts regular expressions, one per line.

Example:

```regex
^FETCH SomeOtherPlugin:
```

Invalid regex patterns are ignored.

## Compatibility

The filter wraps Python `stdout` and `stderr` during ComfyUI prestartup and preserves normal stream methods such as `flush()`, `isatty()`, `fileno()`, `encoding`, and other delegated attributes.

It is designed to coexist with tqdm-style progress output and other console consumers.

## Removal

Delete the `ComfyUI-Console-Cleanup` folder and restart ComfyUI. No files outside the extension directory are modified.
