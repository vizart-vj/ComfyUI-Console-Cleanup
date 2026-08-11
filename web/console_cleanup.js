import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const API = "/console_cleanup";

async function getState() {
    const r = await api.fetchApi(`${API}/config`);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
}

async function setConfig(patch) {
    const r = await api.fetchApi(`${API}/config`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
    });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
}

function css(el, obj) { Object.assign(el.style, obj); return el; }
function div(cls) { const e = document.createElement("div"); if (cls) e.className = cls; return e; }

function row(label, description, key, value, onChange) {
    const wrap = css(div(), {
        display: "grid", gridTemplateColumns: "1fr auto", gap: "12px",
        alignItems: "center", padding: "10px 0", borderBottom: "1px solid var(--border-color, #333)"
    });
    const text = div();
    const title = document.createElement("div");
    title.textContent = label;
    css(title, { fontWeight: "600", marginBottom: "3px" });
    const desc = document.createElement("div");
    desc.textContent = description;
    css(desc, { opacity: "0.7", fontSize: "12px", lineHeight: "1.35" });
    text.append(title, desc);
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = !!value;
    input.addEventListener("change", () => onChange(key, input.checked));
    wrap.append(text, input);
    return wrap;
}

function renderPanel(el) {
    el.innerHTML = "";
    css(el, { padding: "14px", overflow: "auto", height: "100%", boxSizing: "border-box" });

    const heading = document.createElement("h2");
    heading.textContent = "Console Cleanup";
    css(heading, { margin: "0 0 4px 0" });
    const sub = document.createElement("div");
    sub.textContent = "Hide selected backend console noise without disabling the underlying network/update work.";
    css(sub, { opacity: "0.7", fontSize: "12px", marginBottom: "12px", lineHeight: "1.4" });

    const status = div();
    css(status, { padding: "8px 10px", borderRadius: "6px", background: "var(--comfy-input-bg, #222)", marginBottom: "10px", fontSize: "12px" });
    status.textContent = "Loading…";

    const controls = div();
    const customBox = div();
    const buttons = css(div(), { display: "flex", gap: "8px", marginTop: "12px", flexWrap: "wrap" });
    el.append(heading, sub, status, controls, customBox, buttons);

    let current = null;

    const refresh = async () => {
        try {
            const data = await getState();
            current = data.config;
            status.textContent = `Active: ${current.enabled ? "yes" : "no"} · filtered this run: ${data.stats.filtered_total}`;
            controls.innerHTML = "";
            const items = [
                ["Console filtering", "Master switch. Disabling it immediately restores all console output.", "enabled"],
                ["ComfyRegistry progress", "Hides only: FETCH ComfyRegistry Data: X/Y. Enabled by default.", "hide_registry_progress"],
                ["FETCH DATA from: …", "Hides Manager source/path fetch lines. Network fetch itself still happens.", "hide_fetch_data_sources"],
                ["Manager cache/status chatter", "Hides routine cache/registry completion status from ComfyUI-Manager.", "hide_manager_cache_chatter"],
                ["Registry connectivity chatter", "Hides registry connection/fallback messages. Errors from other systems remain visible.", "hide_registry_connectivity_chatter"],
                ["Consecutive duplicate lines", "Suppresses exact consecutive duplicate console lines. Leave off while debugging.", "hide_duplicate_lines"],
            ];
            for (const [label, desc, key] of items) {
                controls.append(row(label, desc, key, current[key], async (k, v) => {
                    try { await setConfig({ [k]: v }); await refresh(); }
                    catch (e) { status.textContent = `Save failed: ${e}`; }
                }));
            }

            customBox.innerHTML = "";
            const ct = document.createElement("div");
            ct.textContent = "Custom line filters (regex, one per line)";
            css(ct, { fontWeight: "600", marginTop: "14px", marginBottom: "5px" });
            const cd = document.createElement("div");
            cd.textContent = "Advanced. A matching console fragment is hidden. Invalid regex lines are ignored.";
            css(cd, { opacity: "0.7", fontSize: "12px", marginBottom: "6px" });
            const ta = document.createElement("textarea");
            ta.value = (current.custom_patterns || []).join("\n");
            ta.placeholder = "Example: ^FETCH SomeOtherPlugin:";
            css(ta, { width: "100%", minHeight: "90px", resize: "vertical", boxSizing: "border-box" });
            const save = document.createElement("button");
            save.textContent = "Save custom filters";
            css(save, { marginTop: "6px" });
            save.onclick = async () => {
                try {
                    await setConfig({ custom_patterns: ta.value.split(/\r?\n/).map(x => x.trim()).filter(Boolean) });
                    await refresh();
                } catch (e) { status.textContent = `Save failed: ${e}`; }
            };
            customBox.append(ct, cd, ta, save);
        } catch (e) {
            status.textContent = `Console Cleanup backend unavailable: ${e}`;
        }
    };

    const reset = document.createElement("button");
    reset.textContent = "Reset defaults";
    reset.onclick = async () => {
        try {
            const r = await api.fetchApi(`${API}/reset`, { method: "POST" });
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            await refresh();
        } catch (e) { status.textContent = `Reset failed: ${e}`; }
    };
    const reload = document.createElement("button");
    reload.textContent = "Refresh stats";
    reload.onclick = refresh;
    buttons.append(reset, reload);
    refresh();
}

app.registerExtension({
    name: "ComfyUI.ConsoleCleanup",
    async setup() {
        if (app.extensionManager?.registerSidebarTab) {
            app.extensionManager.registerSidebarTab({
                id: "console-cleanup",
                icon: "pi pi-filter",
                title: "Console Cleanup",
                tooltip: "Console Cleanup",
                type: "custom",
                render: renderPanel,
            });
        } else {
            // Legacy fallback: expose a simple settings entry so the extension is still discoverable.
            app.ui?.settings?.addSetting?.({
                id: "ConsoleCleanup.Info",
                name: "Console Cleanup: ComfyRegistry FETCH progress is hidden by default (sidebar UI requires newer frontend)",
                type: "boolean",
                defaultValue: true,
            });
        }
    },
});
