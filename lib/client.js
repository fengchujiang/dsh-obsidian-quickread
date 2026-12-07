window.__ModuleLoader__.load({ id: "obsidian-quickread", factory: (require) => {
var module = { exports: {} }; var exports = module.exports;
window.__PKW_CLIENT_LOADED__ = true;
if (window.console && console.log) console.log("[pkw] client bundle registered (script executed)");
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/client/index.tsx
var index_exports = {};
__export(index_exports, {
  apply: () => apply,
  inject: () => inject
});
module.exports = __toCommonJS(index_exports);

// src/client/style.ts
var STYLE_ATTR = "data-pkw-style";
function injectStyle(css) {
  if (typeof document === "undefined" || !css) return;
  const head = document.head;
  if (!head) return;
  let existing = null;
  if (typeof document.querySelector === "function") {
    existing = document.querySelector(`style[${STYLE_ATTR}]`);
  } else if (typeof document.getElementsByTagName === "function") {
    const tags = document.getElementsByTagName("style");
    for (let i = 0; i < (tags?.length || 0); i += 1) {
      const t = tags[i];
      if (t && t.getAttribute && t.getAttribute(STYLE_ATTR)) {
        existing = t;
        break;
      }
    }
  }
  if (existing) {
    if (existing.textContent !== css) existing.textContent = css;
    return;
  }
  const tag = document.createElement("style");
  if (tag && typeof tag.setAttribute === "function") tag.setAttribute(STYLE_ATTR, "1");
  tag.textContent = css;
  head.appendChild(tag);
}

// src/client/Shell.tsx
var import_react10 = __toESM(require("react"), 1);
var import_react_dom = require("react-dom");

// src/client/theme.ts
var import_react = require("react");
var ThemeContext = (0, import_react.createContext)({
  mode: "system",
  resolved: "light",
  setMode: () => {
  }
});
function resolveTheme(mode, prefersDark) {
  if (mode === "system") return prefersDark ? "dark" : "light";
  return mode;
}

// src/client/pages/SettingsPage.tsx
var import_react2 = require("react");

// src/client/api.ts
async function request(path, init) {
  const res = await fetch(path, init);
  const body = await res.json().catch(() => null);
  if (!body) throw new Error(`HTTP ${res.status}\uFF08\u54CD\u5E94\u4E0D\u662F JSON \u5305\u7EDC\uFF09`);
  if (!body.ok) {
    const message = body.error ? `${body.error.message}\uFF08${body.error.code}\uFF09` : `HTTP ${res.status}`;
    throw new Error(message);
  }
  return body.data;
}
function fetchHostStatus() {
  return request("/pkw/host/status");
}
function restartBackend() {
  return request("/pkw/host/restart", { method: "POST" });
}
function startBridgeFromHost() {
  return request("/pkw/host/start-bridge", { method: "POST" });
}
async function apiGet(path) {
  return request(`/pkw/api/v1${path}`);
}
async function apiPost(path, payload) {
  return request(`/pkw/api/v1${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: payload === void 0 ? void 0 : JSON.stringify(payload)
  });
}
async function apiPut(path, payload) {
  return request(`/pkw/api/v1${path}`, {
    method: "PUT",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload)
  });
}
async function apiDelete(path) {
  return request(`/pkw/api/v1${path}`, { method: "DELETE" });
}
function fetchSettings() {
  return apiGet("/settings");
}
function saveSettings(values) {
  return apiPut("/settings", { values });
}
function submitLinks(rawText) {
  return apiPost("/links/submit", { raw_text: rawText });
}
function fetchLinkTasks(state, limit = 100) {
  const q = state ? `?state=${encodeURIComponent(state)}&limit=${limit}` : `?limit=${limit}`;
  return apiGet(`/links/tasks${q}`);
}
function fetchLinkTaskDetail(id) {
  return apiGet(`/links/tasks/${id}`);
}
function retryLinkTask(id) {
  return apiPost(`/links/tasks/${id}/retry`);
}
function deleteLinkTask(id) {
  return apiDelete(`/links/tasks/${id}`);
}
function clearLinks(scope) {
  return apiPost("/links/clear", { scope });
}
function fetchLinksStatus() {
  return apiGet("/links/status");
}
function openLinkNote(path) {
  return apiPost("/links/open", { path });
}

// src/client/components/States.tsx
var import_jsx_runtime = require("react/jsx-runtime");
function Loading({ label = "\u52A0\u8F7D\u4E2D\u2026" }) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-state pkw-state-loading", role: "status", "aria-live": "polite", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "pkw-spinner" }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label })
  ] });
}
function ErrorBox({ message, onRetry }) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-state pkw-state-error", role: "alert", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-state-icon", children: "\u26A0\uFE0F" }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-state-title", children: message }),
    onRetry ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", { type: "button", className: "pkw-btn subtle", onClick: onRetry, children: "\u91CD\u8BD5" }) : null
  ] });
}
function SuccessBanner({ message, onClose }) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-state pkw-state-success", role: "status", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-state-icon", children: "\u2705" }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-state-title", children: message }),
    onClose ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", { type: "button", className: "pkw-btn subtle", onClick: onClose, children: "\u77E5\u9053\u4E86" }) : null
  ] });
}
function PageShell(props) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-page", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-page-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "pkw-page-head-left", children: [
        props.back ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", { type: "button", className: "pkw-btn toolbtn", onClick: props.onBack, children: "\u2190 \u8FD4\u56DE" }) : null,
        /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
          /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: props.title }),
          props.subtitle ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-page-sub", children: props.subtitle }) : null
        ] })
      ] }),
      props.actions ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "pkw-page-actions", children: props.actions }) : null
    ] }),
    props.children
  ] });
}

// src/client/pages/SettingsPage.tsx
var import_jsx_runtime2 = require("react/jsx-runtime");
var CATEGORY_LABELS = {
  general: "\u57FA\u7840\u8BBE\u7F6E",
  obsidian: "Obsidian \u8BBE\u7F6E",
  ai: "AI \u8BBE\u7F6E",
  links: "\u94FE\u63A5\u6536\u85CF\u8BBE\u7F6E",
  weather: "\u5929\u6C14\u8BBE\u7F6E",
  pomodoro: "\u756A\u8304\u65F6\u949F\u8BBE\u7F6E",
  data: "\u6570\u636E\u7BA1\u7406"
};
var CATEGORY_ORDER = ["general", "obsidian", "ai", "links", "weather", "pomodoro", "data"];
function HelpTip({ text, anchorRect }) {
  const tipRef = (0, import_react2.useRef)(null);
  (0, import_react2.useLayoutEffect)(() => {
    if (!anchorRect || !tipRef.current) return;
    const tip = tipRef.current.getBoundingClientRect();
    const gap = 8;
    const margin = 8;
    let top = anchorRect.top - tip.height - gap;
    let placement = "top";
    if (top < margin) {
      placement = "bottom";
      top = anchorRect.bottom + gap;
    }
    if (top + tip.height > window.innerHeight - margin) {
      top = Math.max(margin, window.innerHeight - tip.height - margin);
    }
    let left = anchorRect.left + anchorRect.width / 2 - tip.width / 2;
    left = Math.max(margin, Math.min(left, window.innerWidth - tip.width - margin));
    const el = tipRef.current;
    el.style.top = `${top}px`;
    el.style.left = `${left}px`;
    el.dataset.placement = placement;
    el.style.visibility = "visible";
  }, [anchorRect, text]);
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
    "div",
    {
      ref: tipRef,
      className: "pkw-help-tip pkw-help-tip--fixed",
      role: "tooltip",
      style: { visibility: "hidden" },
      children: text
    }
  );
}
function FieldLabel({
  label,
  help,
  sensitive
}) {
  const [open, setOpen] = (0, import_react2.useState)(false);
  const [anchor, setAnchor] = (0, import_react2.useState)(null);
  const btnRef = (0, import_react2.useRef)(null);
  const hasHelp = Boolean(help && help.trim());
  const show = () => {
    if (btnRef.current) setAnchor(btnRef.current.getBoundingClientRect());
    setOpen(true);
  };
  const hide = () => setOpen(false);
  (0, import_react2.useEffect)(() => {
    if (!open) return;
    const onScroll = () => setOpen(false);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onScroll);
    };
  }, [open]);
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-field-label pkw-field-label-help", children: [
    /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { children: label }),
    sensitive ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { className: "pkw-sensitive-badge", title: "\u654F\u611F\u5B57\u6BB5\uFF0C\u4FDD\u5B58\u540E\u4E0D\u4F1A\u56DE\u663E\u539F\u503C", children: "\u654F\u611F" }) : null,
    hasHelp ? /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("span", { className: "pkw-help", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
        "button",
        {
          ref: btnRef,
          type: "button",
          className: "pkw-help-btn",
          "aria-label": `${label} \u7684\u5E2E\u52A9\u8BF4\u660E`,
          "aria-expanded": open,
          onMouseEnter: show,
          onMouseLeave: hide,
          onFocus: show,
          onBlur: hide,
          onClick: (e) => {
            e.preventDefault();
            if (open) hide();
            else show();
          },
          children: "?"
        }
      ),
      open && help ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(HelpTip, { text: help, anchorRect: anchor }) : null
    ] }) : null
  ] });
}
function FieldRow({
  keyName,
  spec,
  value,
  onChange
}) {
  const label = keyName.split(".").pop() || keyName;
  const sensitive = spec.sensitive;
  const help = spec.help;
  const set = value === void 0 ? false : value !== null && value !== "" && value !== false;
  if (spec.type === "bool") {
    return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(FieldLabel, { label, help }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("label", { className: "pkw-switch", children: [
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          "input",
          {
            type: "checkbox",
            checked: value === true,
            onChange: (e) => onChange(e.target.checked)
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { children: value === true ? "\u5DF2\u5F00\u542F" : "\u5DF2\u5173\u95ED" })
      ] })
    ] });
  }
  if (spec.type === "int" || spec.type === "float") {
    return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(FieldLabel, { label, help }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
        "input",
        {
          className: "pkw-input",
          type: "number",
          step: spec.type === "float" ? 0.1 : 1,
          value: value === void 0 || value === null ? "" : String(value),
          onChange: (e) => onChange(e.target.value === "" ? null : Number(e.target.value))
        }
      )
    ] });
  }
  if (spec.options && spec.options.length > 0) {
    return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(FieldLabel, { label, help }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
        "select",
        {
          className: "pkw-input",
          value: value === void 0 ? "" : String(value),
          onChange: (e) => onChange(e.target.value),
          children: spec.options.map((opt) => /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("option", { value: opt, children: opt }, opt))
        }
      )
    ] });
  }
  if (spec.type === "json") {
    return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(FieldLabel, { label, help }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
        "textarea",
        {
          className: "pkw-textarea",
          rows: 4,
          value: value === void 0 || value === null ? "" : JSON.stringify(value, null, 2),
          onChange: (e) => onChange(e.target.value)
        }
      )
    ] });
  }
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
    /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(FieldLabel, { label, help, sensitive }),
    /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
      "input",
      {
        className: "pkw-input",
        type: sensitive ? "password" : "text",
        placeholder: set ? "\u5DF2\u4FDD\u5B58\uFF08\u4E0D\u56DE\u663E\u539F\u503C\uFF09" : "\u672A\u914D\u7F6E",
        value: sensitive ? "" : value === void 0 || value === null ? "" : String(value),
        onChange: (e) => onChange(e.target.value)
      }
    )
  ] });
}
function DataSection() {
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-section", children: [
    /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-field-label", children: "\u5907\u4EFD / \u6062\u590D" }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-hint", children: "\u914D\u7F6E\u5907\u4EFD\u4E0E\u6062\u590D\u5C06\u5728\u540E\u7EED\u9636\u6BB5\u63A5\u5165\uFF08\u5BFC\u51FA SQLite \u914D\u7F6E\u6863\uFF09\u3002" })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-field-label", children: "\u4EFB\u52A1\u5386\u53F2\u6E05\u7406" }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-hint", children: "\u5728\u94FE\u63A5\u6536\u85CF\u6A21\u5757\u4E2D\u6309\u72B6\u6001\u6279\u91CF\u6E05\u7406\u3002" })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-field-label", children: "\u7F13\u5B58\u6E05\u7406" }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-hint", children: "\u4E34\u65F6\u6587\u4EF6\u4E0E\u7F13\u5B58\u6E05\u7406\u968F\u6A21\u5757\u529F\u80FD\u4EA4\u4ED8\u3002" })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("div", { className: "pkw-fieldrow", children: [
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-field-label", children: "\u65E5\u5FD7\u67E5\u770B" }),
      /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-hint", children: "\u540E\u7AEF\u65E5\u5FD7\uFF1Apython-backend/data/logs/backend.log\u3002" })
    ] })
  ] });
}
function SettingsPage({ onBack }) {
  const [loading, setLoading] = (0, import_react2.useState)(true);
  const [error, setError] = (0, import_react2.useState)(null);
  const [data, setData] = (0, import_react2.useState)(null);
  const [values, setValues] = (0, import_react2.useState)({});
  const [tab, setTab] = (0, import_react2.useState)("general");
  const [saving, setSaving] = (0, import_react2.useState)(false);
  const [success, setSuccess] = (0, import_react2.useState)(null);
  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchSettings();
      setData(res);
      const init = {};
      for (const [key, spec] of Object.entries(res.spec)) {
        if (spec.sensitive) continue;
        const v = res.values[key];
        init[key] = v === void 0 || v === null ? "" : v;
      }
      setValues(init);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };
  (0, import_react2.useEffect)(() => {
    void load();
  }, []);
  const fields = (0, import_react2.useMemo)(() => {
    if (!data) return [];
    return Object.entries(data.spec).filter(([, s]) => s.category === tab).map(([key, spec]) => ({ key, spec }));
  }, [data, tab]);
  const onChange = (key, v) => {
    setValues((prev) => ({ ...prev, [key]: v }));
    setSuccess(null);
  };
  const onSave = async () => {
    setSaving(true);
    setSuccess(null);
    try {
      const res = await saveSettings(values);
      const count = res.saved.length;
      if (res.errors.length > 0) {
        setSuccess(`\u5DF2\u4FDD\u5B58 ${count} \u9879\uFF1B${res.errors.length} \u9879\u5B58\u5728\u9519\u8BEF\uFF0C\u5DF2\u5FFD\u7565\u3002`);
      } else {
        setSuccess(`\u5DF2\u4FDD\u5B58 ${count} \u9879\u8BBE\u7F6E\u3002`);
      }
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(PageShell, { title: "\u8BBE\u7F6E", back: true, onBack, actions: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("button", { type: "button", className: "pkw-btn primary", onClick: onSave, disabled: saving || loading, children: saving ? "\u4FDD\u5B58\u4E2D\u2026" : "\u4FDD\u5B58\u8BBE\u7F6E" }), children: loading ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Loading, { label: "\u8BFB\u53D6\u8BBE\u7F6E\u2026" }) : error && !data ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(ErrorBox, { message: error, onRetry: load }) : /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(import_jsx_runtime2.Fragment, { children: [
    success ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(SuccessBanner, { message: success, onClose: () => setSuccess(null) }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-tabs", children: CATEGORY_ORDER.map((cat) => /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
      "button",
      {
        type: "button",
        className: `pkw-tab${tab === cat ? " active" : ""}`,
        onClick: () => setTab(cat),
        children: CATEGORY_LABELS[cat] ?? cat
      },
      cat
    )) }),
    /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("div", { className: "pkw-section", children: tab === "data" ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(DataSection, {}) : fields.map(({ key, spec }) => /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
      FieldRow,
      {
        keyName: key,
        spec,
        value: values[key],
        onChange: (v) => onChange(key, v)
      },
      key
    )) })
  ] }) });
}

// src/client/pages/HomeView.tsx
var import_react7 = require("react");

// src/client/links/LinksCard.tsx
var import_react3 = require("react");

// src/client/icons.tsx
var import_jsx_runtime3 = require("react/jsx-runtime");
var base = {
  width: 18,
  height: 18,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.7,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true
};
function LinkIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M10 14a4.5 4.5 0 0 0 6.4 0l2.1-2.1a4.5 4.5 0 0 0-6.4-6.4L11 6.6" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M14 10a4.5 4.5 0 0 0-6.4 0L5.5 12.1a4.5 4.5 0 0 0 6.4 6.4L13 17.4" })
  ] });
}
function BookIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M5 4.5h9a3 3 0 0 1 3 3V19a3 3 0 0 0-3-3H5z" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M5 4.5V19" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M19 4.5v14.5" })
  ] });
}
function ChartIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M4 20V4" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M4 20h16" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M8 16v-5M12 16V7M16 16v-3M20 16v-6" })
  ] });
}
function SparkleIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M12 3v4M12 17v4M3 12h4M17 12h4" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "m6.3 6.3 2.8 2.8M14.9 14.9l2.8 2.8M17.7 6.3l-2.8 2.8M9.1 14.9l-2.8 2.8" })
  ] });
}
function ClockIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("circle", { cx: 12, cy: 12, r: 9 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M12 7.5V12l3 1.8" })
  ] });
}
function GearIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("circle", { cx: 12, cy: 12, r: 3.2 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5 5l1.6 1.6M17.4 17.4 19 19M19 5l-1.6 1.6M6.6 17.4 5 19" })
  ] });
}
function SearchIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 16, height: 16, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("circle", { cx: 11, cy: 11, r: 6.5 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "m16 16 4 4" })
  ] });
}
function BellIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 17, height: 17, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M6 9a6 6 0 0 1 12 0c0 4 1.5 5.5 1.5 5.5H4.5S6 13 6 9" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M10 18.5a2 2 0 0 0 4 0" })
  ] });
}
function PlusIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("svg", { ...base, width: 15, height: 15, children: /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M12 5v14M5 12h14" }) });
}
function OpenIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 14, height: 14, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M14 4h6v6" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M20 4 11 13" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M18 13v6H5V6h6" })
  ] });
}
function PlayIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("svg", { ...base, width: 14, height: 14, fill: "currentColor", stroke: "none", children: /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M8 5.2 18.5 12 8 18.8z" }) });
}
function PauseIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 14, height: 14, fill: "currentColor", stroke: "none", children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("rect", { x: 7, y: 5, width: 3.6, height: 14, rx: 1 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("rect", { x: 13.4, y: 5, width: 3.6, height: 14, rx: 1 })
  ] });
}
function CopyIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 14, height: 14, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("rect", { x: 8, y: 8, width: 12, height: 12, rx: 2 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" })
  ] });
}
function FileIcon() {
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: 15, height: 15, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M6 3h8l4 4v14H6z" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M14 3v4h4" })
  ] });
}
function SunIcon({ size } = {}) {
  const s = size ?? 18;
  return /* @__PURE__ */ (0, import_jsx_runtime3.jsxs)("svg", { ...base, width: s, height: s, children: [
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("circle", { cx: 12, cy: 12, r: 4.2 }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M12 2.4v2.2M12 19.4v2.2" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M2.4 12h2.2M19.4 12h2.2" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M5.2 5.2 6.8 6.8M17.2 17.2l1.6 1.6" }),
    /* @__PURE__ */ (0, import_jsx_runtime3.jsx)("path", { d: "M18.8 5.2 17.2 6.8M6.8 17.2 5.2 18.8" })
  ] });
}

// src/client/links/LinksCard.tsx
var import_jsx_runtime4 = require("react/jsx-runtime");
var PLATFORM_ICONS = {
  bilibili: "\u{1F4FA}",
  weixin: "\u{1F4AC}",
  xiaohongshu: "\u{1F4D5}",
  douyin: "\u{1F3B5}",
  youtube: "\u25B6\uFE0F",
  webpage: "\u{1F310}"
};
function StateChip({ t }) {
  let cls = "unset";
  let label = t.state;
  if (t.state === "queued") {
    cls = "unset";
    label = "\u7B49\u5F85\u5904\u7406";
  } else if (t.state === "running") {
    cls = "run";
    label = t.stage || "\u5904\u7406\u4E2D";
  } else if (t.state === "done") {
    cls = t.manual ? "warn" : "ok";
    label = t.manual ? "\u94FE\u63A5\u5361\u7247" : "\u5DF2\u6536\u85CF";
  } else if (t.state === "duplicate") {
    cls = "warn";
    label = "\u91CD\u590D";
  } else if (t.state === "error") {
    cls = "err";
    label = "\u5931\u8D25";
  }
  return /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: `pkw-tst ${cls}`, children: label });
}
function StatusChips({ status, onOpenSettings }) {
  if (!status) return /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-cfgchips", children: /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: "pkw-tst unset", children: "\u72B6\u6001\u52A0\u8F7D\u4E2D\u2026" }) });
  const chip = (level, label) => /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: `pkw-tst ${level} pkw-cfgchip`, onClick: onOpenSettings, title: "\u70B9\u51FB\u6253\u5F00\u8BBE\u7F6E", children: label }, label);
  return /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-cfgchips", children: [
    chip(status.cli_ok ? "ok" : "err", status.cli_ok ? "Obsidian CLI \u2713" : "Obsidian CLI \u2717"),
    chip(status.ai_key_set ? "ok" : "unset", status.ai_key_set ? "AI Key \u2713" : "AI Key \u672A\u914D\u7F6E"),
    chip(status.sessdata_set ? "ok" : "unset", status.sessdata_set ? "SESSDATA \u2713" : "SESSDATA \u672A\u914D\u7F6E"),
    chip(
      status.douyin_cookie_set ? status.douyin_api_ok ? "ok" : "warn" : "unset",
      status.douyin_cookie_set ? status.douyin_api_ok ? "\u6296\u97F3 \u2713" : "\u6296\u97F3 \u89E3\u6790\u670D\u52A1\u672A\u542F\u52A8" : "\u6296\u97F3 \u672A\u914D\u7F6E"
    ),
    chip(status.xhs_cookie_set ? "ok" : "unset", status.xhs_cookie_set ? "\u5C0F\u7EA2\u4E66 \u2713" : "\u5C0F\u7EA2\u4E66 \u672A\u914D\u7F6E"),
    chip(status.vault_path ? "ok" : "err", status.vault ? `Vault\uFF1A${status.vault}` : "Vault \u672A\u914D\u7F6E")
  ] });
}
function LinksCard() {
  const [tasks, setTasks] = (0, import_react3.useState)([]);
  const [status, setStatus] = (0, import_react3.useState)(null);
  const [text, setText] = (0, import_react3.useState)("");
  const [submitting, setSubmitting] = (0, import_react3.useState)(false);
  const [notice, setNotice] = (0, import_react3.useState)(null);
  const [detail, setDetail] = (0, import_react3.useState)(null);
  const [busyId, setBusyId] = (0, import_react3.useState)(null);
  const [showAll, setShowAll] = (0, import_react3.useState)(false);
  const TASKS_COLLAPSED = 2;
  const TASKS_EXPANDED = 9;
  const esRef = (0, import_react3.useRef)(null);
  const openSettings = () => window.dispatchEvent(new CustomEvent("pkw:open-settings"));
  const refreshStatus = async () => {
    try {
      setStatus(await fetchLinksStatus());
    } catch {
    }
  };
  const refreshTasks = async () => {
    try {
      const r = await fetchLinkTasks(void 0, 100);
      setTasks(r.tasks);
    } catch {
    }
  };
  (0, import_react3.useEffect)(() => {
    const es = new EventSource("/pkw/api/v1/links/events");
    esRef.current = es;
    es.onmessage = (ev) => {
      try {
        setTasks(JSON.parse(ev.data));
      } catch {
      }
    };
    es.onerror = () => {
    };
    const poll = setInterval(async () => {
      try {
        const r = await fetchLinkTasks(void 0, 100);
        setTasks(r.tasks);
      } catch {
      }
    }, 4e3);
    const statusTimer = setInterval(async () => {
      try {
        setStatus(await fetchLinksStatus());
      } catch {
      }
    }, 8e3);
    void (async () => {
      try {
        setStatus(await fetchLinksStatus());
      } catch {
      }
    })();
    return () => {
      es.close();
      clearInterval(poll);
      clearInterval(statusTimer);
    };
  }, []);
  const onOpenSettings = () => openSettings();
  const onSubmit = async () => {
    const raw = text.trim();
    if (!raw || submitting) return;
    setSubmitting(true);
    setNotice(null);
    try {
      const res = await submitLinks(raw);
      setText("");
      const parts = [];
      if (res.added.length) parts.push(`\u5DF2\u63D0\u4EA4 ${res.added.length} \u4E2A\u94FE\u63A5`);
      if (res.skipped.length) parts.push(`\u8DF3\u8FC7 ${res.skipped.length} \u4E2A\uFF08${res.skipped[0].reason}\uFF09`);
      setNotice(parts.join("\uFF1B") || "\u672A\u8BC6\u522B\u5230\u94FE\u63A5");
    } catch (e) {
      setNotice(`\u63D0\u4EA4\u5931\u8D25\uFF1A${e.message}`);
    } finally {
      setSubmitting(false);
    }
  };
  const onRetry = async (id) => {
    setBusyId(id);
    try {
      await retryLinkTask(id);
    } catch (e) {
      setNotice(e.message);
    } finally {
      setBusyId(null);
    }
  };
  const onDelete = async (id) => {
    setBusyId(id);
    try {
      await deleteLinkTask(id);
    } catch (e) {
      setNotice(e.message);
    } finally {
      setBusyId(null);
    }
  };
  const onOpenNote = async (path) => {
    try {
      await openLinkNote(path);
    } catch (e) {
      setNotice(e.message);
    }
  };
  const onClear = async () => {
    try {
      await clearLinks("finished");
    } catch (e) {
      setNotice(e.message);
    }
  };
  const onDetail = async (id) => {
    try {
      setDetail(await fetchLinkTaskDetail(id));
    } catch (e) {
      setNotice(e.message);
    }
  };
  const counts = {
    done: tasks.filter((t) => t.state === "done").length,
    active: tasks.filter((t) => t.state === "queued" || t.state === "running").length,
    failed: tasks.filter((t) => t.state === "error").length
  };
  return /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("section", { className: "pkw-card", children: [
    /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-card-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: "pkw-card-icon", children: /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(LinkIcon, {}) }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("h2", { children: "\u94FE\u63A5\u6536\u85CF" }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-card-actions", children: /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: "pkw-btn subtle sm danger", onClick: onClear, title: "\u6E05\u7406\u5DF2\u5B8C\u6210/\u5931\u8D25/\u91CD\u590D\u7684\u4EFB\u52A1\u8BB0\u5F55", children: "\u6E05\u7406\u5DF2\u5B8C\u6210" }) })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(StatusChips, { status, onOpenSettings }),
    /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-link-input", children: [
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(
        "textarea",
        {
          className: "pkw-textarea",
          rows: 3,
          value: text,
          onChange: (e) => setText(e.target.value),
          placeholder: "\u7C98\u8D34\u94FE\u63A5\u6216\u5206\u4EAB\u6587\u6848\uFF0C\u4E00\u884C\u4E00\u4E2A\uFF08\u652F\u6301 B\u7AD9 / \u516C\u4F17\u53F7 / \u5C0F\u7EA2\u4E66 / \u6296\u97F3 / YouTube / \u7F51\u9875\uFF09"
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("button", { type: "button", className: "pkw-btn primary", onClick: onSubmit, disabled: submitting || !text.trim(), children: [
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(PlusIcon, {}),
        " ",
        submitting ? "\u63D0\u4EA4\u4E2D\u2026" : "\u5F00\u59CB\u5904\u7406"
      ] })
    ] }),
    notice ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-link-notice", children: notice }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-link-counts", children: [
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { className: "pkw-tst ok", children: [
        "\u6210\u529F ",
        counts.done
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { className: "pkw-tst run", children: [
        "\u5904\u7406\u4E2D ",
        counts.active
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { className: "pkw-tst err", children: [
        "\u5931\u8D25 ",
        counts.failed
      ] })
    ] }),
    tasks.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-link-empty", children: [
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-link-empty-icon", children: "\u{1F517}" }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { children: "\u6682\u65E0\u4EFB\u52A1 \xB7 \u7C98\u8D34\u94FE\u63A5\u5F00\u59CB\u6536\u85CF" })
    ] }) : /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-tasklist", children: [
      (showAll ? tasks.slice(0, TASKS_EXPANDED) : tasks.slice(0, TASKS_COLLAPSED)).map((t) => /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-taskrow", onClick: () => void onDetail(t.id), children: [
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: "pkw-taskrow-icon", children: PLATFORM_ICONS[t.platform] || "\u{1F310}" }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(StateChip, { t }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-taskrow-main", children: [
          /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-taskrow-title", title: t.title || t.url, children: t.title || t.url }),
          t.state === "running" && t.stage ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-taskrow-sub", children: [
            t.stage,
            " \xB7 ",
            Math.round(t.progress),
            "%"
          ] }) : null,
          t.state === "error" && t.error ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-taskrow-sub pkw-taskrow-err", title: t.error, children: t.error }) : null,
          t.tags ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-taskrow-tags", children: JSON.parse(t.tags).map((tag) => /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { className: "pkw-chip", children: [
            "#",
            tag
          ] }, tag)) }) : null
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-taskrow-acts", onClick: (e) => e.stopPropagation(), children: [
          t.state === "done" && t.note_path ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("button", { type: "button", className: "pkw-btn subtle xs", title: "\u5728 Obsidian \u4E2D\u6253\u5F00", onClick: () => void onOpenNote(t.note_path || ""), children: [
            /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(OpenIcon, {}),
            " \u6253\u5F00"
          ] }) : null,
          t.state === "error" || t.state === "done" && t.manual ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: "pkw-btn subtle xs", disabled: busyId === t.id, onClick: () => void onRetry(t.id), children: "\u91CD\u8BD5" }) : null,
          t.state !== "queued" && t.state !== "running" ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: "pkw-btn subtle xs danger", disabled: busyId === t.id, onClick: () => void onDelete(t.id), children: "\u5220\u9664" }) : null,
          /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(
            "button",
            {
              type: "button",
              className: "pkw-btn subtle xs",
              title: "\u590D\u5236\u94FE\u63A5",
              onClick: () => void navigator.clipboard?.writeText(t.url).catch(() => {
              }),
              children: /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(CopyIcon, {})
            }
          )
        ] })
      ] }, t.id)),
      tasks.length > TASKS_COLLAPSED ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: "pkw-btn subtle sm pkw-tasklist-more", onClick: () => setShowAll(!showAll), children: showAll ? "\u6536\u8D77\u5386\u53F2" : `\u67E5\u770B\u5168\u90E8 ${Math.min(tasks.length, TASKS_EXPANDED)} \u6761\u8BB0\u5F55` }) : null
    ] }),
    detail ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-drawer-mask", onClick: () => setDetail(null), role: "presentation", children: /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("aside", { className: "pkw-drawer", role: "dialog", "aria-label": "\u4EFB\u52A1\u8BE6\u60C5", onClick: (e) => e.stopPropagation(), children: [
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-detail-head", children: [
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("h3", { children: detail.title || detail.url }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: () => setDetail(null), children: "\u5173\u95ED" })
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-detail-meta", children: [
        /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { children: [
          PLATFORM_ICONS[detail.platform] || "\u{1F310}",
          " ",
          detail.platform
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { children: /* @__PURE__ */ (0, import_jsx_runtime4.jsx)(StateChip, { t: detail }) }),
        detail.retry_count ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { children: [
          "\u91CD\u8BD5 ",
          detail.retry_count,
          " \u6B21"
        ] }) : null,
        detail.images_count ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("span", { children: [
          "\u914D\u56FE ",
          detail.images_count,
          " \u5F20"
        ] }) : null,
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { children: detail.created_at })
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-detail-url", children: detail.url }),
      detail.note_path ? /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: "pkw-detail-note", children: [
        "\u{1F4DD} ",
        detail.note_path
      ] }) : null,
      detail.error ? /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-detail-err", children: detail.error }) : null,
      /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("div", { className: "pkw-detail-logs", children: (detail.logs || []).map((l, i) => /* @__PURE__ */ (0, import_jsx_runtime4.jsxs)("div", { className: `pkw-detail-log ${l.level}`, children: [
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: "pkw-log-ts", children: l.ts }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: `pkw-log-lv ${l.level}`, children: l.level }),
        /* @__PURE__ */ (0, import_jsx_runtime4.jsx)("span", { className: "pkw-log-msg", children: l.message })
      ] }, i)) })
    ] }) }) : null
  ] });
}

// src/client/knowledge/KnowledgeCard.tsx
var import_react4 = require("react");
var import_jsx_runtime5 = require("react/jsx-runtime");
var MODE_LABEL = {
  manual: "\u624B\u52A8",
  today: "\u4ECA\u5929",
  "7d": "\u8FD17\u5929",
  "30d": "\u8FD130\u5929"
};
function displayStatus(j) {
  if (j.status === "pending" || j.status === "running") return { label: "\u751F\u6210\u4E2D", cls: "run" };
  if (j.status === "success" || j.status === "partial_success") return { label: "\u6210\u529F", cls: "ok" };
  return { label: "\u5931\u8D25", cls: "err" };
}
function fmtElapsed(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  const m = Math.floor(s / 60);
  return m > 0 ? `${m}\u5206${s % 60}\u79D2` : `${s}\u79D2`;
}
function fmtTime(s) {
  return (s || "").replace("T", " ").slice(5, 16);
}
function NotePicker({ onConfirm, onClose }) {
  const [data, setData] = (0, import_react4.useState)(null);
  const [q, setQ] = (0, import_react4.useState)("");
  const [folder, setFolder] = (0, import_react4.useState)("");
  const [tag, setTag] = (0, import_react4.useState)("");
  const [srcFilter, setSrcFilter] = (0, import_react4.useState)("");
  const [sort, setSort] = (0, import_react4.useState)("mtime");
  const [sel, setSel] = (0, import_react4.useState)(/* @__PURE__ */ new Set());
  const [loading, setLoading] = (0, import_react4.useState)(true);
  const load = (0, import_react4.useCallback)(async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (q) p.set("q", q);
      if (folder) p.set("folder", folder);
      if (tag) p.set("tag", tag);
      if (srcFilter) p.set("has_source", srcFilter);
      if (sort) p.set("sort", sort);
      setData(await apiGet(`/knowledge/notes?${p}`));
    } catch {
    }
    setLoading(false);
  }, [q, folder, tag, srcFilter, sort]);
  (0, import_react4.useEffect)(() => {
    void load();
  }, [load]);
  const toggle = (path) => {
    setSel((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  };
  const selectAll = () => {
    if (!data) return;
    setSel(new Set(data.notes.map((n) => n.path)));
  };
  return /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-modal-mask", onClick: onClose, children: /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-modal", onClick: (e) => e.stopPropagation(), children: [
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-modal-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { children: "\u9009\u62E9 Obsidian \u7B14\u8BB0" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: onClose, children: "\u2715" })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-np-filters", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "input",
        {
          className: "pkw-input",
          placeholder: "\u641C\u7D22\u6807\u9898\u6216\u8DEF\u5F84\u2026",
          value: q,
          onChange: (e) => setQ(e.target.value)
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("select", { className: "pkw-input", value: folder, onChange: (e) => setFolder(e.target.value), children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "", children: "\u5168\u90E8\u6587\u4EF6\u5939" }),
        (data?.folders || []).map((f) => /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: f, children: f }, f))
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("select", { className: "pkw-input", value: tag, onChange: (e) => setTag(e.target.value), children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "", children: "\u5168\u90E8\u6807\u7B7E" }),
        (data?.tags || []).map((t) => /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: t, children: t }, t))
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("select", { className: "pkw-input", value: srcFilter, onChange: (e) => setSrcFilter(e.target.value), children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "", children: "\u5168\u90E8\u6765\u6E90" }),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "1", children: "\u6709 source" }),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "0", children: "\u65E0 source" })
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("select", { className: "pkw-input", value: sort, onChange: (e) => setSort(e.target.value), children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "mtime", children: "\u6309\u4FEE\u6539\u65F6\u95F4" }),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "ctime", children: "\u6309\u521B\u5EFA\u65F6\u95F4" }),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("option", { value: "title", children: "\u6309\u6807\u9898" })
      ] })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-np-list", children: loading ? /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-np-empty", children: "\u52A0\u8F7D\u4E2D\u2026" }) : !data || data.notes.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-np-empty", children: "\u6CA1\u6709\u7B26\u5408\u6761\u4EF6\u7684\u7B14\u8BB0" }) : data.notes.map((n) => /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("label", { className: "pkw-np-row", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("input", { type: "checkbox", checked: sel.has(n.path), onChange: () => toggle(n.path) }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-np-title", children: n.title || n.path }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-np-folder", children: n.folder }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: `pkw-np-src ${n.has_source ? "yes" : "no"}`, children: n.has_source ? `source\xD7${n.source_count}` : "\u65E0 source" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-np-date", children: (n.mtime || "").slice(0, 10) })
    ] }, n.path)) }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-np-foot", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: selectAll, children: "\u5168\u9009\u5F53\u524D" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-btn subtle sm",
          onClick: () => setSel(/* @__PURE__ */ new Set()),
          children: "\u6E05\u7A7A"
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("span", { className: "pkw-np-count", children: [
        "\u5DF2\u9009 ",
        sel.size,
        " / ",
        data?.total ?? 0,
        " \u7BC7"
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-btn primary",
          disabled: sel.size === 0,
          onClick: () => {
            onConfirm(Array.from(sel));
            onClose();
          },
          children: "\u786E\u8BA4\u9009\u62E9"
        }
      )
    ] })
  ] }) });
}
function QuickConfirm({ range, data, onConfirm, onClose }) {
  return /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-modal-mask", onClick: onClose, children: /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-modal", onClick: (e) => e.stopPropagation(), children: [
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-modal-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("span", { children: [
        MODE_LABEL[range],
        "\u7B14\u8BB0\uFF08",
        data.total,
        " \u7BC7\uFF09"
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: onClose, children: "\u2715" })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-quick-meta", children: [
      "\u6709 source\uFF1A",
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("b", { children: data.with_source }),
      " \xB7 \u65E0 source\uFF1A",
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("b", { children: data.without_source }),
      "\xB7 \u539F\u59CB\u8D44\u6599\u5171 ",
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("b", { children: data.source_count }),
      " \u6761"
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-np-list", children: data.notes.map((n) => /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-np-row", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-np-title", children: n.title || n.path }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-np-date", children: n.matched_date }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: `pkw-np-src ${n.has_source ? "yes" : "no"}`, children: n.has_source ? `source\xD7${n.source_count}` : "\u65E0 source" })
    ] }, n.path)) }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-np-foot", children: /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
      "button",
      {
        type: "button",
        className: "pkw-btn primary",
        disabled: data.notes.length === 0,
        onClick: () => {
          onConfirm(data.notes.map((n) => n.path));
          onClose();
        },
        children: "\u5F00\u59CB\u6574\u7406"
      }
    ) })
  ] }) });
}
function KnowledgeCard() {
  const [text, setText] = (0, import_react4.useState)("");
  const [selected, setSelected] = (0, import_react4.useState)([]);
  const [showPicker, setShowPicker] = (0, import_react4.useState)(false);
  const [quickRange, setQuickRange] = (0, import_react4.useState)(null);
  const [quickData, setQuickData] = (0, import_react4.useState)(null);
  const [jobs, setJobs] = (0, import_react4.useState)([]);
  const [busy, setBusy] = (0, import_react4.useState)(false);
  const [notice, setNotice] = (0, import_react4.useState)(null);
  const [noticeKind, setNoticeKind] = (0, import_react4.useState)("err");
  const [showAllJobs, setShowAllJobs] = (0, import_react4.useState)(false);
  const [mode, setMode] = (0, import_react4.useState)("incremental");
  const [depth, setDepth] = (0, import_react4.useState)("source_based");
  const [savingCfg, setSavingCfg] = (0, import_react4.useState)(false);
  const taRef = (0, import_react4.useRef)(null);
  (0, import_react4.useEffect)(() => {
    void (async () => {
      try {
        const r = await apiGet("/settings");
        const v = r.values || {};
        if (v["knowledge.mode"] === "fresh" || v["knowledge.mode"] === "incremental") {
          setMode(v["knowledge.mode"]);
        }
        if (v["knowledge.depth"] === "external_enhanced" || v["knowledge.depth"] === "source_based") {
          setDepth(v["knowledge.depth"]);
        }
      } catch {
      }
    })();
  }, []);
  const saveSetting = async (key, value) => {
    setSavingCfg(true);
    try {
      await apiPut("/settings", { values: { [key]: value } });
    } catch (e) {
      setNoticeKind("err");
      setNotice(`\u4FDD\u5B58\u5931\u8D25\uFF1A${e.message}`);
    } finally {
      setSavingCfg(false);
    }
  };
  const changeMode = (v) => {
    setMode(v);
    void saveSetting("knowledge.mode", v);
  };
  const changeDepth = (v) => {
    setDepth(v);
    void saveSetting("knowledge.depth", v);
  };
  const loadJobs = (0, import_react4.useCallback)(async () => {
    try {
      const r = await apiGet("/knowledge/jobs?limit=20");
      setJobs(r.jobs);
    } catch {
    }
  }, []);
  (0, import_react4.useEffect)(() => {
    void loadJobs();
    const t = setInterval(loadJobs, 3e3);
    return () => clearInterval(t);
  }, [loadJobs]);
  const loadQuick = async (range) => {
    setBusy(true);
    try {
      setQuickData(await apiGet(`/knowledge/quick-range?range=${range}`));
      setQuickRange(range);
    } catch (e) {
      setNoticeKind("err");
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const createJob = async (mode2, raw, paths, force = false) => {
    setBusy(true);
    setNotice(null);
    try {
      await apiPost("/knowledge/jobs", { mode: mode2, raw_text: raw, note_paths: paths, force });
      setText("");
      setSelected([]);
      await loadJobs();
      setNotice(null);
    } catch (e) {
      setNoticeKind("err");
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const retryJob = async (id) => {
    setBusy(true);
    try {
      await apiPost(`/knowledge/jobs/${id}/retry`);
      await loadJobs();
    } catch (e) {
      setNoticeKind("err");
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const cancelJob = async (id) => {
    setBusy(true);
    try {
      await apiPost(`/knowledge/jobs/${id}/cancel`);
      await loadJobs();
    } catch (e) {
      setNoticeKind("err");
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const openInObsidian = (path) => {
    void openLinkNote(path).catch(() => {
    });
  };
  const canStart = (text.trim().length > 0 || selected.length > 0) && !busy;
  const JOBS_COLLAPSED = 2;
  const JOBS_EXPANDED = 10;
  const visibleJobs = jobs.slice(0, showAllJobs ? JOBS_EXPANDED : JOBS_COLLAPSED);
  return /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("section", { className: "pkw-card", children: [
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-card-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-card-icon", children: /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(BookIcon, {}) }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("h2", { children: "\u77E5\u8BC6\u5F52\u7EB3" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-card-actions", children: /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-hint", children: "\u539F\u6587 + \u7B14\u8BB0 \u2192 \u77E5\u8BC6\u4E13\u9898" }) })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
      "textarea",
      {
        ref: taRef,
        className: "pkw-textarea pkw-know-ta",
        rows: 3,
        placeholder: "\u7C98\u8D34\u9700\u8981\u6574\u7406\u7684\u539F\u59CB\u5185\u5BB9\uFF08\u53EF\u9009\uFF09\uFF0C\u6216\u4ECE\u4E0B\u65B9\u9009\u62E9 Obsidian \u7B14\u8BB0\u2026",
        value: text,
        onChange: (e) => setText(e.target.value)
      }
    ),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-toolbar", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)(
        "button",
        {
          type: "button",
          className: "pkw-btn subtle sm",
          onClick: () => setShowPicker(true),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(PlusIcon, {}),
            " \u9009\u62E9\u7B14\u8BB0"
          ]
        }
      ),
      selected.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("span", { className: "pkw-know-selcount", children: [
        "\u5DF2\u9009 ",
        selected.length,
        " \u7BC7"
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-quick-label", children: "\u5FEB\u6377\uFF1A" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-btn subtle sm",
          disabled: busy,
          onClick: () => void loadQuick("today"),
          children: "\u4ECA\u5929"
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-btn subtle sm",
          disabled: busy,
          onClick: () => void loadQuick("7d"),
          children: "7\u5929"
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-btn subtle sm",
          disabled: busy,
          onClick: () => void loadQuick("30d"),
          children: "30\u5929"
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)(
        "button",
        {
          type: "button",
          className: "pkw-btn primary pkw-know-start",
          disabled: !canStart,
          onClick: () => void createJob("manual", text, selected),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(SparkleIcon, {}),
            " ",
            busy ? "\u63D0\u4EA4\u4E2D\u2026" : "\u5F00\u59CB\u6574\u7406"
          ]
        }
      )
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-cfg", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-cfg-label", children: "\u6574\u7406\u6A21\u5F0F" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-seg", children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
          "button",
          {
            type: "button",
            className: mode === "incremental" ? "active" : "",
            disabled: savingCfg,
            onClick: () => changeMode("incremental"),
            title: "\u8BC6\u522B\u4E4B\u524D\u7684\u4E13\u9898\u6210\u679C\uFF0C\u53EA\u6574\u7406\u65B0\u589E/\u53D8\u5316\u5185\u5BB9\u5E76\u66F4\u65B0\u5DF2\u6709\u4E13\u9898",
            children: "\u589E\u91CF\u6574\u7406"
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
          "button",
          {
            type: "button",
            className: mode === "fresh" ? "active" : "",
            disabled: savingCfg,
            onClick: () => changeMode("fresh"),
            title: "\u5FFD\u7565\u5386\u53F2\uFF0C\u5168\u90E8\u91CD\u65B0\u5F52\u7EB3",
            children: "\u5168\u65B0\u6574\u7406"
          }
        )
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-cfg-label", children: "\u53D1\u6563\u6DF1\u5EA6" }),
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-seg", children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
          "button",
          {
            type: "button",
            className: depth === "source_based" ? "active" : "",
            disabled: savingCfg,
            onClick: () => changeDepth("source_based"),
            title: "\u4EE5\u539F\u59CB\u8D44\u6599\u603B\u7ED3\u4E3A\u4E3B\uFF0C\u589E\u52A0\u4EA4\u53C9\u5206\u6790\u4E0E\u77E5\u8BC6\u6269\u5C55",
            children: "\u4EE5\u539F\u8D44\u6599\u4E3A\u4E3B"
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
          "button",
          {
            type: "button",
            className: depth === "external_enhanced" ? "active" : "",
            disabled: savingCfg,
            onClick: () => changeDepth("external_enhanced"),
            title: "\u6DF1\u5165\u8DE8\u9886\u57DF\u5173\u8054\u4E0E\u673A\u4F1A\u53D1\u73B0\uFF0C\u5141\u8BB8\u5F15\u5165\u5916\u90E8\u7406\u8BBA\u4E0E\u6848\u4F8B",
            children: "\u5916\u90E8\u77E5\u8BC6\u8865\u5145"
          }
        )
      ] })
    ] }),
    notice ? /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: `pkw-know-notice${noticeKind === "ok" ? " ok" : ""}`, children: notice }) : null,
    jobs.length > 0 ? /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-jobs", children: [
      /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-jobs-head", children: [
        /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { children: "\u6574\u7406\u4EFB\u52A1" }),
        jobs.length > JOBS_COLLAPSED && /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
          "button",
          {
            type: "button",
            className: "pkw-btn subtle sm",
            onClick: () => setShowAllJobs((v) => !v),
            children: showAllJobs ? "\u6536\u8D77" : `\u67E5\u770B\u5168\u90E8 ${Math.min(jobs.length, JOBS_EXPANDED)} \u6761`
          }
        )
      ] }),
      visibleJobs.map((j) => {
        const st = displayStatus(j);
        return /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-job", children: [
          /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-job-row", children: [
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: `pkw-know-status ${st.cls}`, children: st.label }),
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-job-mode", children: MODE_LABEL[j.mode] || j.mode }),
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-job-note-count", children: j.note_paths?.length ? `${j.note_paths.length} \u7BC7` : "\u539F\u6587" }),
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-job-time", children: fmtTime(j.created_at) })
          ] }),
          j.status === "running" || j.status === "pending" ? /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-job-stage", children: [
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-progress-bar", children: /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { style: { width: `${Math.round((j.progress || 0) * 100)}%` } }) }),
            /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-stage-text", children: j.stage || "\u51C6\u5907\u4E2D" }),
            /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("span", { className: "pkw-know-elapsed", children: [
              "\u603B\u8017\u65F6 ",
              fmtElapsed(j.elapsed_seconds)
            ] })
          ] }) : null,
          j.outputs && j.outputs.length > 0 ? /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("div", { className: "pkw-know-job-outputs", children: j.outputs.map((o, i) => /* @__PURE__ */ (0, import_jsx_runtime5.jsx)("span", { className: "pkw-know-out ok", children: /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
            "button",
            {
              type: "button",
              className: "pkw-know-out-link",
              onClick: () => void openInObsidian(o.path),
              children: o.kind === "article" ? "\u{1F4C4} \u77E5\u8BC6\u5F52\u7EB3" : "\u{1F9E0} \u601D\u7EF4\u5BFC\u56FE"
            }
          ) }, i)) }) : null,
          /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("div", { className: "pkw-know-job-ops", children: [
            (j.status === "pending" || j.status === "running") && /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
              "button",
              {
                type: "button",
                className: "pkw-btn subtle xs",
                onClick: () => void cancelJob(j.id),
                children: "\u53D6\u6D88"
              }
            ),
            j.status === "failed" && /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
              "button",
              {
                type: "button",
                className: "pkw-btn subtle xs",
                onClick: () => void retryJob(j.id),
                children: "\u91CD\u8BD5"
              }
            ),
            (j.status === "success" || j.status === "partial_success") && /* @__PURE__ */ (0, import_jsx_runtime5.jsxs)("span", { className: "pkw-know-done-time", children: [
              "\u5B8C\u6210 ",
              fmtTime(j.finished_at || ""),
              " \xB7 \u8017\u65F6 ",
              fmtElapsed(j.elapsed_seconds)
            ] })
          ] })
        ] }, j.id);
      })
    ] }) : null,
    showPicker && /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
      NotePicker,
      {
        onConfirm: (paths) => {
          setSelected(paths);
          setShowPicker(false);
          if (paths.length > 0) {
            setNoticeKind("ok");
            setNotice(`\u5DF2\u9009\u62E9 ${paths.length} \u7BC7\u7B14\u8BB0\uFF0C\u70B9\u53F3\u4FA7\u300C\u5F00\u59CB\u6574\u7406\u300D\u5373\u53EF\u751F\u6210\u77E5\u8BC6\u4E13\u9898`);
          }
        },
        onClose: () => setShowPicker(false)
      }
    ),
    quickRange && quickData && /* @__PURE__ */ (0, import_jsx_runtime5.jsx)(
      QuickConfirm,
      {
        range: quickRange,
        data: quickData,
        onConfirm: (paths) => void createJob(quickRange, "", paths),
        onClose: () => setQuickRange(null)
      }
    )
  ] });
}

// src/client/dataview/DataviewCard.tsx
var import_react5 = require("react");
var import_jsx_runtime6 = require("react/jsx-runtime");
var TYPE_LABEL = {
  folder: "\u6587\u4EF6\u5939",
  tag: "\u6807\u7B7E",
  filename: "\u6587\u4EF6\u540D\u79F0",
  ctime: "\u521B\u5EFA\u65F6\u95F4",
  mtime: "\u4FEE\u6539\u65F6\u95F4",
  field: "\u81EA\u5B9A\u4E49\u5B57\u6BB5"
};
var RANGE_LABEL = {
  today: "\u4ECA\u5929",
  week: "\u6700\u8FD17\u5929",
  d30: "\u6700\u8FD130\u5929",
  d90: "\u6700\u8FD190\u5929",
  custom: "\u81EA\u5B9A\u4E49"
};
var _id = 0;
function newCond(type) {
  _id += 1;
  return {
    id: _id,
    type,
    folders: [],
    folderMode: "in",
    tags: [],
    tagMode: "in",
    filename: "",
    filenameMode: "contains",
    range: "week",
    start: "",
    end: "",
    fieldName: "",
    fieldOp: "contains",
    fieldValue: ""
  };
}
function condToLeaf(c) {
  switch (c.type) {
    case "folder":
      return c.folders.length ? {
        type: "folder",
        values: c.folders,
        mode: c.folderMode === "in" ? "include" : "exclude"
      } : null;
    case "tag":
      return c.tags.length ? {
        type: "tag",
        values: c.tags,
        mode: c.tagMode === "in" ? "include" : "exclude"
      } : null;
    case "filename":
      return c.filename.trim() ? {
        type: "filename",
        value: c.filename.trim(),
        op: c.filenameMode
      } : null;
    case "ctime":
    case "mtime":
      if (c.range === "custom" && !c.start && !c.end) return null;
      return { type: "time", field: c.type, range: c.range, start: c.start, end: c.end };
    case "field":
      if (!c.fieldName || c.fieldOp !== "exists" && !c.fieldValue.trim()) return null;
      return { type: "field", name: c.fieldName, op: c.fieldOp, value: c.fieldValue.trim() };
  }
}
function DataviewCard() {
  const [meta, setMeta] = (0, import_react5.useState)(null);
  const [conds, setConds] = (0, import_react5.useState)([]);
  const [logic, setLogic] = (0, import_react5.useState)("AND");
  const [busy, setBusy] = (0, import_react5.useState)(false);
  const [notice, setNotice] = (0, import_react5.useState)(null);
  const [result, setResult] = (0, import_react5.useState)(null);
  const addMenuRef = (0, import_react5.useRef)(null);
  (0, import_react5.useEffect)(() => {
    void (async () => {
      try {
        setMeta(await apiGet("/dataview/meta"));
      } catch {
        setMeta(null);
      }
    })();
  }, []);
  const addCond = (type) => {
    setConds((prev) => [...prev, newCond(type)]);
  };
  const updateCond = (id, patch) => {
    setConds((prev) => prev.map((c) => c.id === id ? { ...c, ...patch } : c));
  };
  const removeCond = (id) => setConds((prev) => prev.filter((c) => c.id !== id));
  const buildTree = () => {
    const leaves = conds.map(condToLeaf).filter(Boolean);
    if (leaves.length === 0) return null;
    if (leaves.length === 1) return leaves[0];
    return { op: logic, children: leaves };
  };
  const conditionSummary = () => {
    const parts = conds.map((c) => {
      const mode = "folderMode" in c && c.folderMode || "tagMode" in c && c.tagMode;
      const rel = c.type === "folder" ? c.folderMode === "in" ? "\u5C5E\u4E8E" : "\u4E0D\u5C5E\u4E8E" : c.type === "tag" ? c.tagMode === "in" ? "\u5305\u542B" : "\u4E0D\u5305\u542B" : c.type === "filename" ? { contains: "\u5305\u542B", notcontains: "\u4E0D\u5305\u542B", equals: "\u7B49\u4E8E" }[c.filenameMode] : "";
      switch (c.type) {
        case "folder":
          return `\u6587\u4EF6\u5939${rel} ${c.folders.join("/") || "(\u672A\u9009)"}`;
        case "tag":
          return `\u6807\u7B7E${rel} ${c.tags.map((t) => "#" + t).join("/") || "(\u672A\u9009)"}`;
        case "filename":
          return `\u6587\u4EF6\u540D\u79F0${rel} "${c.filename || "(\u672A\u586B)"}"`;
        case "ctime":
          return `\u521B\u5EFA\u65F6\u95F4 ${RANGE_LABEL[c.range] || ""}${c.range === "custom" ? ` ${c.start}~${c.end}` : ""}`;
        case "mtime":
          return `\u4FEE\u6539\u65F6\u95F4 ${RANGE_LABEL[c.range] || ""}${c.range === "custom" ? ` ${c.start}~${c.end}` : ""}`;
        case "field":
          return `\u5B57\u6BB5 ${c.fieldName} ${c.fieldOp === "exists" ? "\u5B58\u5728" : `${c.fieldOp} "${c.fieldValue}"`}`;
      }
    });
    return parts.join(` ${logic} `);
  };
  const onCreate = async () => {
    if (conds.length === 0) {
      setNotice("\u8BF7\u5148\u6DFB\u52A0\u81F3\u5C11\u4E00\u4E2A\u7B5B\u9009\u6761\u4EF6");
      return;
    }
    setBusy(true);
    setNotice(null);
    setResult(null);
    try {
      const r = await apiPost("/dataview/note", {
        name: "",
        // 后端生成「Dataview查询+时间戳」
        description: conditionSummary(),
        tree: buildTree(),
        sort_field: "mtime",
        sort_dir: "DESC",
        condition_summary: conditionSummary()
      });
      setResult({ ok: true, name: r.name, path: r.note_path });
      void openLinkNote(r.note_path).catch(() => {
      });
    } catch (e) {
      setResult({ ok: false, name: "Dataview\u67E5\u8BE2", error: e.message });
    } finally {
      setBusy(false);
    }
  };
  const renderCond = (c) => /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-cf-row", children: [
    /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-cf-type", children: TYPE_LABEL[c.type] }),
    c.type === "folder" || c.type === "tag" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(
        "select",
        {
          className: "pkw-input pkw-cf-mode",
          value: c.type === "folder" ? c.folderMode : c.tagMode,
          onChange: (e) => updateCond(c.id, c.type === "folder" ? { folderMode: e.target.value } : { tagMode: e.target.value }),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "in", children: c.type === "folder" ? "\u5C5E\u4E8E" : "\u5305\u542B" }),
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "notin", children: c.type === "folder" ? "\u4E0D\u5C5E\u4E8E" : "\u4E0D\u5305\u542B" })
          ]
        }
      ),
      c.type === "folder" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(
        "select",
        {
          className: "pkw-input pkw-cf-val",
          multiple: false,
          size: 1,
          value: c.folders[0] || "",
          onChange: (e) => updateCond(c.id, { folders: e.target.value ? [e.target.value] : [] }),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "", children: "\u9009\u62E9\u6587\u4EF6\u5939\u2026" }),
            (meta?.folders || []).map((f) => /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: f, children: f }, f))
          ]
        }
      ) : /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("div", { className: "pkw-chips pkw-cf-chips", children: (meta?.tags || []).slice(0, 10).map((t) => {
        const clean = t.replace(/^#/, "");
        return /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
          "button",
          {
            type: "button",
            className: `pkw-chip pkw-chip-btn${c.tags.includes(clean) ? " sel" : ""}`,
            onClick: () => updateCond(c.id, {
              tags: c.tags.includes(clean) ? c.tags.filter((x) => x !== clean) : [...c.tags, clean]
            }),
            children: t
          },
          t
        );
      }) })
    ] }) : null,
    c.type === "filename" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(
        "select",
        {
          className: "pkw-input pkw-cf-mode",
          value: c.filenameMode,
          onChange: (e) => updateCond(c.id, { filenameMode: e.target.value }),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "contains", children: "\u5305\u542B" }),
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "notcontains", children: "\u4E0D\u5305\u542B" }),
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "equals", children: "\u7B49\u4E8E" })
          ]
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
        "input",
        {
          className: "pkw-input pkw-cf-val",
          value: c.filename,
          onChange: (e) => updateCond(c.id, { filename: e.target.value }),
          placeholder: "\u6587\u4EF6\u540D\u5173\u952E\u5B57"
        }
      )
    ] }) : null,
    c.type === "ctime" || c.type === "mtime" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
        "select",
        {
          className: "pkw-input pkw-cf-mode",
          value: c.range,
          onChange: (e) => updateCond(c.id, { range: e.target.value }),
          children: Object.entries(RANGE_LABEL).map(([k, v]) => /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: k, children: v }, k))
        }
      ),
      c.range === "custom" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
          "input",
          {
            type: "date",
            className: "pkw-input pkw-cf-date",
            value: c.start,
            onChange: (e) => updateCond(c.id, { start: e.target.value })
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-cf-sep", children: "~" }),
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
          "input",
          {
            type: "date",
            className: "pkw-input pkw-cf-date",
            value: c.end,
            onChange: (e) => updateCond(c.id, { end: e.target.value })
          }
        )
      ] }) : null
    ] }) : null,
    c.type === "field" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(
        "select",
        {
          className: "pkw-input pkw-cf-mode",
          value: c.fieldName,
          onChange: (e) => updateCond(c.id, { fieldName: e.target.value }),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "", children: "\u9009\u62E9\u5B57\u6BB5\u2026" }),
            (meta?.fields || []).map((f) => /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: f, children: f }, f))
          ]
        }
      ),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(
        "select",
        {
          className: "pkw-input pkw-cf-mode",
          value: c.fieldOp,
          onChange: (e) => updateCond(c.id, { fieldOp: e.target.value }),
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "contains", children: "\u5305\u542B" }),
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "equals", children: "\u7B49\u4E8E" }),
            /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("option", { value: "exists", children: "\u5B58\u5728" })
          ]
        }
      ),
      c.fieldOp !== "exists" ? /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
        "input",
        {
          className: "pkw-input pkw-cf-val",
          value: c.fieldValue,
          onChange: (e) => updateCond(c.id, { fieldValue: e.target.value }),
          placeholder: "\u5B57\u6BB5\u503C"
        }
      ) : null
    ] }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
      "button",
      {
        type: "button",
        className: "pkw-btn subtle sm",
        title: "\u5220\u9664\u6B64\u6761\u4EF6",
        onClick: () => removeCond(c.id),
        children: "\u2715"
      }
    )
  ] }, c.id);
  return /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("section", { className: "pkw-card", children: [
    /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-card-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-card-icon", children: /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(ChartIcon, {}) }),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("h2", { children: "Dataview \u53EF\u89C6\u5316\u67E5\u8BE2" }),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("div", { className: "pkw-card-actions", children: /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-know-hint", children: meta ? `\u7D22\u5F15 ${meta.total} \u7BC7 \xB7 \u5B57\u6BB5 ${meta.fields.length} \u4E2A` : "\u7D22\u5F15\u52A0\u8F7D\u4E2D\u2026" }) })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-cf-zone", children: [
      conds.length > 1 ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-field-row", children: [
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-field-label", children: "\u6761\u4EF6\u5173\u7CFB" }),
        /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-seg", children: [
          /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
            "button",
            {
              type: "button",
              className: logic === "AND" ? "active" : "",
              onClick: () => setLogic("AND"),
              children: "AND\uFF08\u5168\u90E8\u6EE1\u8DB3\uFF09"
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
            "button",
            {
              type: "button",
              className: logic === "OR" ? "active" : "",
              onClick: () => setLogic("OR"),
              children: "OR\uFF08\u4EFB\u4E00\u6EE1\u8DB3\uFF09"
            }
          )
        ] })
      ] }) : null,
      conds.map(renderCond),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-cf-add", ref: addMenuRef, children: [
        /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("span", { className: "pkw-btn subtle sm pkw-cf-add-label", children: [
          /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(PlusIcon, {}),
          " \u6DFB\u52A0\u6761\u4EF6\uFF1A"
        ] }),
        Object.keys(TYPE_LABEL).map((t) => /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: () => addCond(t), children: TYPE_LABEL[t] }, t))
      ] })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: "pkw-know-actions", children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("button", { type: "button", className: "pkw-btn primary", onClick: onCreate, disabled: busy, children: [
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(FileIcon, {}),
        " ",
        busy ? "\u751F\u6210\u4E2D\u2026" : "\u751F\u6210\u67E5\u8BE2\u7B14\u8BB0"
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-know-hint", children: "\u7B14\u8BB0\u540D\u9ED8\u8BA4\u300CDataview\u67E5\u8BE2+\u65F6\u95F4\u6233\u300D\uFF0C\u5199\u5165 05_Dashboards" })
    ] }),
    notice ? /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("div", { className: "pkw-link-notice", children: notice }) : null,
    result ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)("div", { className: `pkw-know-preview-row pkw-know-result ${result.ok ? "ok" : "err"}`, children: [
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-preview-title", children: result.name }),
      /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: `pkw-tst ${result.ok ? "ok" : "err"}`, children: result.ok ? "\u6210\u529F" : "\u5931\u8D25" }),
      result.ok ? /* @__PURE__ */ (0, import_jsx_runtime6.jsxs)(import_jsx_runtime6.Fragment, { children: [
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-know-path", children: result.path }),
        /* @__PURE__ */ (0, import_jsx_runtime6.jsx)(
          "button",
          {
            type: "button",
            className: "pkw-btn subtle sm",
            onClick: () => void openLinkNote(result.path || "").catch((e) => setNotice(e.message)),
            children: "\u6253\u5F00\u7B14\u8BB0"
          }
        )
      ] }) : /* @__PURE__ */ (0, import_jsx_runtime6.jsx)("span", { className: "pkw-know-fail-err", children: result.error })
    ] }) : null
  ] });
}

// src/client/pomodoro/PomodoroCard.tsx
var import_react6 = require("react");
var import_jsx_runtime7 = require("react/jsx-runtime");
var MODE_LABEL2 = { focus: "\u4E13\u6CE8", short: "\u77ED\u4F11\u606F", long: "\u957F\u4F11\u606F" };
var MODE_COLOR = { focus: "#3b82f6", short: "#2e9e5b", long: "#d99a1a" };
function fmt(sec) {
  const s = Math.max(0, Math.round(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
function Ring({ progress, color, size = 132 }) {
  const stroke = 7;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const p = Math.max(0, Math.min(1, progress));
  return /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("svg", { width: size, height: size, viewBox: `0 0 ${size} ${size}`, "aria-hidden": "true", children: [
    /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
      "circle",
      {
        cx: size / 2,
        cy: size / 2,
        r,
        fill: "none",
        stroke: "var(--pkw-border)",
        strokeWidth: stroke
      }
    ),
    /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
      "circle",
      {
        cx: size / 2,
        cy: size / 2,
        r,
        fill: "none",
        stroke: color,
        strokeWidth: stroke,
        strokeLinecap: "round",
        strokeDasharray: `${c}`,
        strokeDashoffset: `${c * (1 - p)}`,
        transform: `rotate(-90 ${size / 2} ${size / 2})`,
        style: { transition: "stroke-dashoffset 900ms linear, stroke 200ms ease" }
      }
    )
  ] });
}
function beep() {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(1e-4, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + 0.02);
    gain.gain.exponentialRampToValueAtTime(1e-4, ctx.currentTime + 0.9);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.95);
    setTimeout(() => void ctx.close(), 1200);
  } catch {
  }
}
function PomodoroCard() {
  const [state, setState] = (0, import_react6.useState)(null);
  const [stats, setStats] = (0, import_react6.useState)(null);
  const [tick, setTick] = (0, import_react6.useState)(0);
  const [busy, setBusy] = (0, import_react6.useState)(false);
  const [notice, setNotice] = (0, import_react6.useState)(null);
  const [showConfig, setShowConfig] = (0, import_react6.useState)(false);
  const lastFinishRef = (0, import_react6.useRef)(null);
  const refresh = (0, import_react6.useCallback)(async () => {
    try {
      const st = await apiGet("/pomodoro/state");
      setState(st);
      if (st.just_finished && st.just_finished !== lastFinishRef.current) {
        lastFinishRef.current = st.just_finished;
        if (st.config.sound) beep();
        if (st.config.notify && typeof Notification !== "undefined") {
          if (Notification.permission === "granted") {
            new Notification("Obsidian\u5FEB\u8BFB \xB7 \u756A\u8304\u949F", {
              body: `${MODE_LABEL2[st.just_finished] || ""}\u9636\u6BB5\u7ED3\u675F\uFF0C\u4E0B\u4E00\u9636\u6BB5\uFF1A${MODE_LABEL2[st.mode] || ""}`
            });
          } else if (Notification.permission !== "denied") {
            void Notification.requestPermission();
          }
        }
      }
    } catch {
    }
  }, []);
  const refreshStats = (0, import_react6.useCallback)(async () => {
    try {
      setStats(await apiGet("/pomodoro/stats?period=day"));
    } catch {
    }
  }, []);
  (0, import_react6.useEffect)(() => {
    void refresh();
    void refreshStats();
    const t = setInterval(refresh, 5e3);
    const t2 = setInterval(refreshStats, 3e4);
    return () => {
      clearInterval(t);
      clearInterval(t2);
    };
  }, [refresh, refreshStats]);
  (0, import_react6.useEffect)(() => {
    const t = setInterval(() => setTick((n) => n + 1), 1e3);
    return () => clearInterval(t);
  }, []);
  const localRemaining = (() => {
    if (!state) return 0;
    if (!state.running) return state.remaining_seconds;
    return Math.max(0, state.remaining_seconds - tick);
  })();
  const localProgress = state ? state.planned_seconds ? 1 - localRemaining / state.planned_seconds : 0 : 0;
  const act = async (path, body) => {
    setBusy(true);
    setNotice(null);
    try {
      const st = body === void 0 ? await apiPost(`/pomodoro/${path}`) : await apiPost(`/pomodoro/${path}`, body);
      setState(st);
      setTick(0);
      void refreshStats();
    } catch (e) {
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  };
  const saveConfig = async (patch) => {
    try {
      await apiPut("/pomodoro/config", patch);
      await refresh();
    } catch (e) {
      setNotice(e.message);
    }
  };
  const mode = state?.mode || "focus";
  const color = MODE_COLOR[mode] || MODE_COLOR.focus;
  const cfg = state?.config;
  return /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("section", { className: "pkw-card", children: [
    /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-card-head", children: [
      /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("span", { className: "pkw-card-icon", children: /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(ClockIcon, {}) }),
      /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("h2", { children: "\u756A\u8304\u65F6\u949F" }),
      /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-card-actions", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("span", { className: "pkw-know-hint", children: [
          "\u5DF2\u5B8C\u6210 ",
          state?.cycle_done ?? 0,
          " \u4E2A",
          cfg ? ` \xB7 \u957F\u4F11\u6BCF ${cfg.long_interval} \u4E2A` : ""
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: () => setShowConfig((v) => !v), children: showConfig ? "\u6536\u8D77\u8BBE\u7F6E" : "\u8BBE\u7F6E" })
      ] })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-main", children: [
      /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-ring", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(Ring, { progress: localProgress, color }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-ring-text", children: [
          /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("div", { className: "pkw-pomo-clock", children: fmt(localRemaining) }),
          /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-mode", style: { color }, children: [
            MODE_LABEL2[mode],
            state?.paused ? " \xB7 \u5DF2\u6682\u505C" : state?.running ? " \xB7 \u8FDB\u884C\u4E2D" : " \xB7 \u5F85\u5F00\u59CB"
          ] })
        ] })
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-side", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-actions", children: [
          !state?.active ? /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)(
            "button",
            {
              type: "button",
              className: "pkw-btn primary",
              disabled: busy,
              onClick: () => void act("start"),
              children: [
                /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(PlayIcon, {}),
                " \u5F00\u59CB",
                MODE_LABEL2[mode]
              ]
            }
          ) : state.paused ? /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)(
            "button",
            {
              type: "button",
              className: "pkw-btn primary",
              disabled: busy,
              onClick: () => void act("resume"),
              children: [
                /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(PlayIcon, {}),
                " \u7EE7\u7EED"
              ]
            }
          ) : /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)(
            "button",
            {
              type: "button",
              className: "pkw-btn primary",
              disabled: busy,
              onClick: () => void act("pause"),
              children: [
                /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(PauseIcon, {}),
                " \u6682\u505C"
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
            "button",
            {
              type: "button",
              className: "pkw-btn subtle sm",
              disabled: busy || !state?.active,
              onClick: () => void act("skip"),
              children: "\u8DF3\u8FC7"
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
            "button",
            {
              type: "button",
              className: "pkw-btn subtle sm danger",
              disabled: busy || !state?.active,
              onClick: () => void act("reset"),
              children: "\u91CD\u7F6E"
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-stats", children: [
          "\u4ECA\u65E5\uFF1A\u5B8C\u6210 ",
          /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("b", { children: stats?.focus_done ?? 0 }),
          " \u4E2A \xB7 \u4E13\u6CE8 ",
          /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("b", { children: stats?.focus_minutes ?? 0 }),
          " \u5206\u949F",
          stats?.interrupted ? ` \xB7 \u4E2D\u65AD ${stats.interrupted} \u6B21` : "",
          stats?.avg_minutes ? ` \xB7 \u5E73\u5747 ${stats.avg_minutes} \u5206\u949F` : ""
        ] }),
        notice ? /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("div", { className: "pkw-link-notice", children: notice }) : null
      ] })
    ] }),
    showConfig && cfg ? /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("div", { className: "pkw-pomo-config", children: [
      [
        ["focus", "\u4E13\u6CE8", 1, 180],
        ["short", "\u77ED\u4F11\u606F", 1, 60],
        ["long", "\u957F\u4F11\u606F", 1, 120],
        ["long_interval", "\u957F\u4F11\u95F4\u9694", 2, 12]
      ].map(([key, label, min, max]) => /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("label", { className: "pkw-pomo-field", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("span", { children: label }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
          "input",
          {
            className: "pkw-input",
            type: "number",
            min,
            max,
            defaultValue: cfg[key],
            onBlur: (e) => {
              const v = Number(e.target.value);
              if (Number.isFinite(v) && v >= min && v <= max && v !== cfg[key]) {
                void saveConfig({ [key]: v });
              }
            }
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("span", { className: "pkw-pomo-unit", children: key === "long_interval" ? "\u4E2A" : "\u5206\u949F" })
      ] }, key)),
      /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("label", { className: "pkw-pomo-field", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("span", { children: "\u7CFB\u7EDF\u901A\u77E5" }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
          "input",
          {
            type: "checkbox",
            checked: cfg.notify,
            onChange: (e) => void saveConfig({ notify: e.target.checked })
          }
        )
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime7.jsxs)("label", { className: "pkw-pomo-field", children: [
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)("span", { children: "\u63D0\u793A\u97F3" }),
        /* @__PURE__ */ (0, import_jsx_runtime7.jsx)(
          "input",
          {
            type: "checkbox",
            checked: cfg.sound,
            onChange: (e) => void saveConfig({ sound: e.target.checked })
          }
        )
      ] })
    ] }) : null
  ] });
}

// src/client/pages/HomeView.tsx
var import_jsx_runtime8 = require("react/jsx-runtime");
function pad(n) {
  return n < 10 ? `0${n}` : String(n);
}
var WEEKDAYS = ["\u65E5", "\u4E00", "\u4E8C", "\u4E09", "\u56DB", "\u4E94", "\u516D"];
var LUNAR_DAYS = [
  "\u521D\u4E00",
  "\u521D\u4E8C",
  "\u521D\u4E09",
  "\u521D\u56DB",
  "\u521D\u4E94",
  "\u521D\u516D",
  "\u521D\u4E03",
  "\u521D\u516B",
  "\u521D\u4E5D",
  "\u521D\u5341",
  "\u5341\u4E00",
  "\u5341\u4E8C",
  "\u5341\u4E09",
  "\u5341\u56DB",
  "\u5341\u4E94",
  "\u5341\u516D",
  "\u5341\u4E03",
  "\u5341\u516B",
  "\u5341\u4E5D",
  "\u4E8C\u5341",
  "\u5EFF\u4E00",
  "\u5EFF\u4E8C",
  "\u5EFF\u4E09",
  "\u5EFF\u56DB",
  "\u5EFF\u4E94",
  "\u5EFF\u516D",
  "\u5EFF\u4E03",
  "\u5EFF\u516B",
  "\u5EFF\u4E5D",
  "\u4E09\u5341"
];
var LUNAR_MONTHS = [
  "\u6B63\u6708",
  "\u4E8C\u6708",
  "\u4E09\u6708",
  "\u56DB\u6708",
  "\u4E94\u6708",
  "\u516D\u6708",
  "\u4E03\u6708",
  "\u516B\u6708",
  "\u4E5D\u6708",
  "\u5341\u6708",
  "\u51AC\u6708",
  "\u814A\u6708"
];
var LUNAR_INFO = [
  19416,
  19168,
  42352,
  21717,
  53856,
  55632,
  91476,
  22176,
  39632,
  21970,
  19168,
  42422,
  42192,
  53840,
  119381,
  46400,
  54944,
  44450,
  38320,
  84343,
  18800,
  42160,
  46261,
  27216,
  27968,
  109396,
  11104,
  38256,
  21234,
  18800,
  25958,
  54432,
  59984,
  28309,
  23248,
  11104,
  100067,
  37600,
  116951,
  51536,
  54432,
  120998,
  46416,
  22176,
  107956,
  9680,
  37584,
  53938,
  43344,
  46423,
  27808,
  46416,
  86869,
  19872,
  42416,
  83315,
  21168,
  43432,
  59728,
  27296,
  44710,
  43856,
  19296,
  43748,
  42352,
  21088,
  62051,
  55632,
  23383,
  22176,
  38608,
  19925,
  19152,
  42192,
  54484,
  53840,
  54616,
  46400,
  46496,
  103846,
  38320,
  18864,
  43380,
  42160,
  45690,
  27216,
  27968,
  44870,
  43872,
  38256,
  19189,
  18800,
  25776,
  29859,
  59984,
  27480,
  23232,
  43872,
  38613,
  37600,
  51552,
  55636,
  54432,
  55888,
  30034,
  22176,
  43959,
  9680,
  37584,
  51893,
  43344,
  46240,
  47780,
  44368,
  21977,
  19360,
  42416,
  86390,
  21168,
  43312,
  31060,
  27296,
  44368,
  23378,
  19296,
  42726,
  42208,
  53856,
  60005,
  54576,
  23200,
  30371,
  38608,
  19195,
  19152,
  42192,
  118966,
  53840,
  54560,
  56645,
  46496,
  22224,
  21938,
  18864,
  42359,
  42160,
  43600,
  111189,
  27936,
  44448,
  84835,
  37744,
  18936,
  18800,
  25776,
  92326,
  59984,
  27424,
  108228,
  43744,
  41696,
  53987,
  51552,
  54615,
  54432,
  55888,
  23893,
  22176,
  42704,
  21972,
  21200,
  43448,
  43344,
  46240,
  46758,
  44368,
  21920,
  43940,
  42416,
  21168,
  45683,
  26928,
  29495,
  27296,
  44368,
  84821,
  19296,
  42352,
  21732,
  53600,
  59752,
  54560,
  55968,
  92838,
  22224,
  19168,
  43476,
  41680,
  53584,
  62034,
  54560
];
function lunarYearDays(y) {
  let sum = 348;
  for (let i = 32768; i > 8; i >>= 1) sum += LUNAR_INFO[y - 1900] & i ? 1 : 0;
  return sum + leapDays(y);
}
function leapMonth(y) {
  return LUNAR_INFO[y - 1900] & 15;
}
function leapDays(y) {
  if (leapMonth(y)) return LUNAR_INFO[y - 1900] & 65536 ? 30 : 29;
  return 0;
}
function monthDays(y, m) {
  return LUNAR_INFO[y - 1900] & 65536 >> m ? 30 : 29;
}
function toLunar(date) {
  let offset = Math.floor((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - Date.UTC(1900, 0, 31)) / 864e5);
  if (offset < 0) return "";
  let year = 1900;
  while (year < 2101 && offset >= lunarYearDays(year)) {
    offset -= lunarYearDays(year);
    year += 1;
  }
  if (year > 2100) return "";
  const leap = leapMonth(year);
  let isLeap = false;
  let month = 1;
  while (month < 13 && offset >= (isLeap ? leapDays(year) : monthDays(year, month))) {
    offset -= isLeap ? leapDays(year) : monthDays(year, month);
    if (!isLeap && leap === month) {
      isLeap = true;
    } else {
      if (isLeap) isLeap = false;
      month += 1;
    }
  }
  if (leap === month && !isLeap && offset >= leapDays(year)) {
    offset -= leapDays(year);
    isLeap = true;
  }
  const dayName = LUNAR_DAYS[offset] || "";
  const monthName = (isLeap ? "\u95F0" : "") + (LUNAR_MONTHS[month - 1] || "");
  return `${monthName}${dayName}`;
}
function useClock() {
  const [now, setNow] = (0, import_react7.useState)(() => /* @__PURE__ */ new Date());
  (0, import_react7.useEffect)(() => {
    const timer = setInterval(() => setNow(/* @__PURE__ */ new Date()), 1e3);
    return () => clearInterval(timer);
  }, []);
  return now;
}
function TimeHero({ city, onCityChange }) {
  const now = useClock();
  const lunar = toLunar(now);
  const [editing, setEditing] = (0, import_react7.useState)(false);
  const [draft, setDraft] = (0, import_react7.useState)("");
  const [matches, setMatches] = (0, import_react7.useState)([]);
  const [checking, setChecking] = (0, import_react7.useState)(false);
  const inputRef = (0, import_react7.useRef)(null);
  (0, import_react7.useEffect)(() => {
    if (editing) inputRef.current?.focus();
  }, [editing]);
  const searchCity = async (kw) => {
    setDraft(kw);
    if (kw.trim().length < 1) {
      setMatches([]);
      return;
    }
    setChecking(true);
    try {
      const r = await apiGet(
        `/weather/search?q=${encodeURIComponent(kw.trim())}`
      );
      setMatches((r.matches || []).map((m) => m.name));
    } catch {
      setMatches([]);
    } finally {
      setChecking(false);
    }
  };
  const commitCity = async (name) => {
    const value = name.trim();
    if (!value) return;
    setEditing(false);
    setMatches([]);
    try {
      await apiPut("/settings", { values: { "weather.city": value } });
    } catch {
    }
    onCityChange(value);
  };
  return /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("section", { className: "pkw-hero-time", children: [
    /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-hero-time-clock", children: [
      pad(now.getHours()),
      ":",
      pad(now.getMinutes()),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("span", { className: "pkw-hero-time-sec", children: [
        ":",
        pad(now.getSeconds())
      ] })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-hero-time-side", children: [
      /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-hero-time-date", children: [
        /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("span", { children: [
          now.getFullYear(),
          "\u5E74",
          now.getMonth() + 1,
          "\u6708",
          now.getDate(),
          "\u65E5"
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("span", { className: "pkw-hero-time-week", children: [
          "\u661F\u671F",
          WEEKDAYS[now.getDay()]
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-hero-time-lunar", children: lunar || "\u2014" })
      ] }),
      editing ? /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-hero-city-edit", children: [
        /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
          "input",
          {
            ref: inputRef,
            className: "pkw-hero-city-input",
            value: draft,
            placeholder: "\u8F93\u5165\u57CE\u5E02\u540D\uFF0C\u5982 \u4E0A\u6D77",
            onChange: (e) => void searchCity(e.target.value),
            onKeyDown: (e) => {
              if (e.key === "Enter") void commitCity(matches[0] || draft);
              if (e.key === "Escape") {
                setEditing(false);
                setMatches([]);
              }
            },
            onBlur: () => {
              setTimeout(() => {
                setEditing(false);
                setMatches([]);
              }, 180);
            }
          }
        ),
        checking ? /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-hero-city-hint", children: "\u67E5\u627E\u4E2D\u2026" }) : null,
        matches.length > 0 ? /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("div", { className: "pkw-hero-city-matches", children: matches.map((m) => /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
          "button",
          {
            type: "button",
            className: "pkw-hero-city-item",
            onMouseDown: (e) => e.preventDefault(),
            onClick: () => void commitCity(m),
            children: m
          },
          m
        )) }) : null
      ] }) : /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)(
        "button",
        {
          type: "button",
          className: "pkw-hero-city",
          title: "\u70B9\u51FB\u4FEE\u6539\u57CE\u5E02\uFF08\u652F\u6301\u6A21\u7CCA\u67E5\u627E\uFF09",
          onClick: () => {
            setDraft(city || "");
            setEditing(true);
          },
          children: [
            /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-hero-city-icon", children: "\u{1F4CD}" }),
            /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-hero-city-name", children: city || "\u672A\u8BBE\u7F6E\u57CE\u5E02" }),
            /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-hero-city-pen", children: "\u270E" })
          ]
        }
      )
    ] })
  ] });
}
function WeatherAnim({ kind }) {
  const isSunny = kind === "clear" || kind === "mainly-clear";
  const isPartly = kind === "partly-cloudy";
  const isCloudy = kind === "overcast" || kind === "fog";
  const isRain = kind === "drizzle" || kind === "rain";
  const isSnow = kind === "snow" || kind === "snow-showers";
  const isThunder = kind === "thunder";
  const cloudCount = isSunny ? 1 : isPartly ? 2 : 3;
  const clouds = Array.from({ length: cloudCount }, (_, i) => {
    const size = [46, 34, 26][i] || 30;
    const top = [8, 44, 62][i] ?? 20;
    const right = [10, 52, 30][i] ?? 20;
    const dur = [26, 34, 21][i] ?? 28;
    const delay = [-4, -13, -8][i] ?? 0;
    return { size, top, right, dur, delay, i };
  });
  const drops = Array.from({ length: 26 }, (_, i) => ({
    left: 1 + i * 3.8,
    dur: 0.95 + i % 5 * 0.14,
    delay: -(i * 0.075)
  }));
  const flakes = Array.from({ length: 18 }, (_, i) => ({
    left: 2 + i * 5.4,
    dur: 4 + i % 4 * 0.95,
    delay: -(i * 0.32),
    size: 5 + i % 3
  }));
  const fogs = [
    { top: "26%", dur: "7.5s", delay: "0s" },
    { top: "48%", dur: "9.5s", delay: "-2s" },
    { top: "68%", dur: "6.5s", delay: "-4s" }
  ];
  return /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-wx", "aria-hidden": "true", children: [
    isSunny || isPartly ? /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)(import_jsx_runtime8.Fragment, { children: [
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-wx-sun" }),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-wx-rays" })
    ] }) : null,
    clouds.map((c) => /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
      "span",
      {
        className: "pkw-wx-cloud",
        style: {
          width: c.size,
          height: c.size * 0.56,
          top: `${c.top}%`,
          right: `${c.right}%`,
          animationDuration: `${c.dur}s`,
          animationDelay: `${c.delay}s`
        }
      },
      `c${c.i}`
    )),
    (isRain || isThunder) && drops.map((d, i) => /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
      "span",
      {
        className: "pkw-wx-drop",
        style: {
          left: `${d.left}%`,
          animationDuration: `${d.dur}s`,
          animationDelay: `${d.delay}s`
        }
      },
      `d${i}`
    )),
    isSnow && flakes.map((f, i) => /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
      "span",
      {
        className: "pkw-wx-flake",
        style: {
          left: `${f.left}%`,
          width: f.size,
          height: f.size,
          animationDuration: `${f.dur}s`,
          animationDelay: `${f.delay}s`
        }
      },
      `f${i}`
    )),
    (isCloudy || kind === "fog") && fogs.map((f, i) => /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
      "span",
      {
        className: "pkw-wx-fog",
        style: { top: f.top, animationDuration: f.dur, animationDelay: f.delay }
      },
      `g${i}`
    )),
    isThunder ? /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-wx-flash" }) : null
  ] });
}
function WeatherHero({ city, onCity }) {
  const [data, setData] = (0, import_react7.useState)(null);
  const [error, setError] = (0, import_react7.useState)(null);
  const [loading, setLoading] = (0, import_react7.useState)(true);
  const lastCityRef = (0, import_react7.useRef)(null);
  const load = async (force = false) => {
    setLoading(true);
    setError(null);
    try {
      const r = force ? await apiPost("/weather/refresh") : await apiGet("/weather/now");
      setData(r);
      lastCityRef.current = r.city;
      onCity?.(r.city);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };
  (0, import_react7.useEffect)(() => {
    if (city && city === lastCityRef.current) return;
    void load(!!city);
  }, [city]);
  (0, import_react7.useEffect)(() => {
    const t = setInterval(() => void load(), 30 * 60 * 1e3);
    return () => clearInterval(t);
  }, []);
  const wxKind = data?.forecast?.[0]?.icon || "partly-cloudy";
  return /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("section", { className: "pkw-hero-weather", "data-wx": wxKind, children: [
    /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(WeatherAnim, { kind: wxKind }),
    /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(
      "button",
      {
        type: "button",
        className: "pkw-weather-refresh",
        onClick: () => void load(true),
        disabled: loading,
        title: "\u5237\u65B0\u5929\u6C14",
        children: loading ? "\u2026" : "\u21BB"
      }
    ),
    error ? /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-weather-empty", children: [
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { children: "\u5929\u6C14\u83B7\u53D6\u5931\u8D25" }),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("button", { type: "button", className: "pkw-btn subtle sm", onClick: () => void load(true), children: "\u91CD\u8BD5" })
    ] }) : data ? /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("div", { className: "pkw-weather-row", children: data.forecast.slice(0, 6).map((d, i) => /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)(
      "div",
      {
        className: "pkw-weather-col",
        title: `${d.date} ${d.desc} ${Math.round(d.temp_max)}\xB0/${Math.round(d.temp_min)}\xB0`,
        children: [
          /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-weather-name", children: i === 0 ? "\u4ECA\u5929" : d.weekday.replace("\u5468", "") }),
          /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("span", { className: "pkw-weather-info", children: [
            /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("span", { className: "pkw-weather-desc", children: d.desc }),
            /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("span", { className: "pkw-weather-temp", children: [
              Math.round(d.temp_max),
              "\xB0/",
              Math.round(d.temp_min),
              "\xB0"
            ] })
          ] })
        ]
      },
      d.date
    )) }) : /* @__PURE__ */ (0, import_jsx_runtime8.jsx)("div", { className: "pkw-weather-empty", children: "\u6B63\u5728\u83B7\u53D6\u5929\u6C14\u2026" })
  ] });
}
function HomeView() {
  const [city, setCity] = (0, import_react7.useState)("");
  const [cityLoaded, setCityLoaded] = (0, import_react7.useState)(false);
  (0, import_react7.useEffect)(() => {
    void (async () => {
      try {
        const r = await apiGet("/settings");
        const saved = String(r.values?.["weather.city"] ?? "").trim();
        if (saved) setCity(saved);
      } catch {
      }
      setCityLoaded(true);
    })();
  }, []);
  return /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-home", children: [
    /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-hero", children: [
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(TimeHero, { city, onCityChange: setCity }),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(WeatherHero, { city: cityLoaded ? city : "", onCity: setCity })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime8.jsxs)("div", { className: "pkw-home-grid", children: [
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(LinksCard, {}),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(KnowledgeCard, {}),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(DataviewCard, {}),
      /* @__PURE__ */ (0, import_jsx_runtime8.jsx)(PomodoroCard, {})
    ] })
  ] });
}

// src/client/StatusChip.tsx
var import_react8 = require("react");
var import_jsx_runtime9 = require("react/jsx-runtime");
function StatusChip() {
  const [status, setStatus] = (0, import_react8.useState)(null);
  const [reachable, setReachable] = (0, import_react8.useState)(true);
  const [restarting, setRestarting] = (0, import_react8.useState)(false);
  (0, import_react8.useEffect)(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const next = await fetchHostStatus();
        if (!cancelled) {
          setStatus(next);
          setReachable(true);
        }
      } catch {
        if (!cancelled) setReachable(false);
      }
    };
    void load();
    const timer = setInterval(load, 3e3);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);
  const state = !reachable ? "down" : status?.status === "ready" ? "ready" : status?.status === "starting" ? "starting" : "down";
  const onRestart = async () => {
    setRestarting(true);
    try {
      await restartBackend();
    } catch {
    }
    setTimeout(() => setRestarting(false), 1200);
  };
  return /* @__PURE__ */ (0, import_jsx_runtime9.jsxs)("div", { className: `pkw-statuschip st-${state}`, role: "status", children: [
    /* @__PURE__ */ (0, import_jsx_runtime9.jsx)("span", { className: "pkw-dot" }),
    /* @__PURE__ */ (0, import_jsx_runtime9.jsx)("span", { children: state === "ready" ? `\u540E\u7AEF\u5C31\u7EEA :${status?.port ?? ""}` : state === "starting" ? "\u540E\u7AEF\u542F\u52A8\u4E2D\u2026" : "\u540E\u7AEF\u79BB\u7EBF" }),
    state !== "ready" ? /* @__PURE__ */ (0, import_jsx_runtime9.jsx)("button", { type: "button", className: "pkw-linkbtn", onClick: onRestart, disabled: restarting, children: restarting ? "\u91CD\u542F\u4E2D\u2026" : "\u91CD\u542F" }) : null
  ] });
}

// src/client/services.ts
var import_react9 = require("react");
var SERVICE_LABELS = {
  obsidian: "Obsidian",
  cli_bridge: "CLI \u6865",
  douyin: "\u6296\u97F3\u89E3\u6790"
};
function useStartServices() {
  const [starting, setStarting] = (0, import_react9.useState)(false);
  const [result, setResult] = (0, import_react9.useState)(null);
  const [message, setMessage] = (0, import_react9.useState)(null);
  const [kind, setKind] = (0, import_react9.useState)("ok");
  const start = (0, import_react9.useCallback)(async () => {
    if (starting) return null;
    setStarting(true);
    setMessage("\u6B63\u5728\u542F\u52A8\u670D\u52A1\uFF08Obsidian \u2192 CLI \u6865 \u2192 \u6296\u97F3\u89E3\u6790\uFF09\u2026");
    setKind("ok");
    try {
      let r = await apiPost("/links/start-services");
      const bridgeFailed = r.services.some(
        (s) => s.name === "cli_bridge" && !s.ok && s.action === "cli_unavailable"
      );
      if (bridgeFailed) {
        setMessage("CLI \u6865\u53D7\u9650\uFF0C\u6B63\u5728\u7531\u5BBF\u4E3B\u91CD\u542F\u6865\u2026");
        let hostOk = false;
        try {
          const h = await startBridgeFromHost();
          hostOk = h.ok === true;
        } catch (e) {
          hostOk = false;
        }
        if (hostOk) {
          for (let i = 0; i < 6; i += 1) {
            await new Promise((r2) => setTimeout(r2, 1200));
            const retry = await apiPost("/links/start-services");
            const b = retry.services.find((s) => s.name === "cli_bridge");
            if (b?.ok) {
              r = retry;
              break;
            }
          }
        }
      }
      setResult(r);
      if (r.ok) {
        const parts = [];
        if (r.started.length) {
          parts.push(`\u5DF2\u542F\u52A8 ${r.started.map((n) => SERVICE_LABELS[n] || n).join("\u3001")}`);
        }
        if (r.already.length) {
          parts.push(`${r.already.map((n) => SERVICE_LABELS[n] || n).join("\u3001")} \u5DF2\u5728\u8FD0\u884C`);
        }
        setKind("ok");
        setMessage(parts.join("\uFF1B") || "\u5168\u90E8\u670D\u52A1\u5DF2\u5C31\u7EEA");
      } else {
        const failed = r.failed.map((f) => SERVICE_LABELS[f.name] || f.name).join("\u3001");
        setKind("err");
        const reasons = r.failed.map((f) => `${SERVICE_LABELS[f.name] || f.name}\uFF1A${f.detail}`).join(" \uFF5C ");
        setMessage(`${failed} \u672A\u80FD\u542F\u52A8 \u2014 ${reasons}`);
      }
      return r;
    } catch (e) {
      setKind("err");
      setMessage(`\u542F\u52A8\u5931\u8D25\uFF1A${e.message}`);
      return null;
    } finally {
      setStarting(false);
    }
  }, [starting]);
  return { start, starting, result, message, kind, clear: (0, import_react9.useCallback)(() => setMessage(null), []) };
}
function useAutoClear(message, kind, clear) {
  (0, import_react9.useEffect)(() => {
    if (!message || kind !== "ok") return;
    const t = setTimeout(clear, 6e3);
    return () => clearTimeout(t);
  }, [message, kind, clear]);
}

// src/client/Shell.tsx
var import_jsx_runtime10 = require("react/jsx-runtime");
function usePrefersDark() {
  const [dark, setDark] = (0, import_react10.useState)(
    () => typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)").matches : false
  );
  (0, import_react10.useEffect)(() => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = (e) => setDark(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);
  return dark;
}
function useHostHeight() {
  const ref = import_react10.default.useRef(null);
  import_react10.default.useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const apply2 = () => {
      const rect = el.getBoundingClientRect();
      const viewport = document.documentElement.clientHeight || window.innerHeight;
      const available = Math.max(240, Math.floor(viewport - rect.top - 8));
      const topOffset = Math.max(0, Math.round(rect.top));
      document.documentElement.style.setProperty("--pkw-host-top", topOffset + "px");
      let parentLimit = Number.POSITIVE_INFINITY;
      const parent = el.parentElement;
      if (parent) {
        const pcs = getComputedStyle(parent);
        const constrained = pcs.display !== "contents" && pcs.height !== "auto" && pcs.height !== "";
        if (constrained) {
          const parentH = parent.getBoundingClientRect().height;
          if (parentH > 100) parentLimit = Math.floor(parentH);
        }
      }
      el.style.height = Math.min(available, parentLimit) + "px";
    };
    apply2();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(apply2) : null;
    if (ro) {
      ro.observe(document.documentElement);
      if (el.parentElement) ro.observe(el.parentElement);
    }
    window.addEventListener("resize", apply2);
    const timers = [80, 300, 800].map((ms) => window.setTimeout(apply2, ms));
    return () => {
      timers.forEach((t) => window.clearTimeout(t));
      window.removeEventListener("resize", apply2);
      ro?.disconnect();
    };
  }, []);
  return ref;
}
function WorkspaceShell(_props) {
  const [settingsOpen, setSettingsOpen] = (0, import_react10.useState)(false);
  const prefersDark = usePrefersDark();
  const [mode, setMode] = (0, import_react10.useState)("system");
  const resolved = (0, import_react10.useMemo)(() => resolveTheme(mode, prefersDark), [mode, prefersDark]);
  const rootRef = useHostHeight();
  (0, import_react10.useEffect)(() => {
    document.documentElement.setAttribute("data-pkw-theme", resolved);
  }, [resolved]);
  (0, import_react10.useEffect)(() => {
    const onOpenSettings = () => setSettingsOpen(true);
    window.addEventListener("pkw:open-settings", onOpenSettings);
    return () => window.removeEventListener("pkw:open-settings", onOpenSettings);
  }, []);
  const themeCtx = (0, import_react10.useMemo)(() => ({ mode, resolved, setMode }), [mode, resolved]);
  const svc = useStartServices();
  useAutoClear(svc.message, svc.kind, svc.clear);
  return /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(ThemeContext.Provider, { value: themeCtx, children: /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: "pkw-root pkw-app", "data-theme": resolved, ref: rootRef, children: [
    /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("header", { className: "pkw-topbar", children: [
      /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: "pkw-topbar-brand", children: [
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("div", { className: "pkw-brand-logo", children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(SunIcon, { size: 16 }) }),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: "pkw-topbar-brand-text", children: [
          /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("h1", { children: "Obsidian\u5FEB\u8BFB" }),
          /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("div", { className: "pkw-topbar-sub", children: "\u4E2A\u4EBA\u751F\u4EA7\u529B\u4E0E\u77E5\u8BC6\u7BA1\u7406" })
        ] })
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: "pkw-topbar-actions", children: [
        /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)(
          "button",
          {
            type: "button",
            className: "pkw-btn primary sm pkw-start-all",
            onClick: () => void svc.start(),
            disabled: svc.starting,
            title: "\u4E00\u952E\u542F\u52A8 Obsidian + CLI \u6865 + \u6296\u97F3\u89E3\u6790\uFF08\u9759\u9ED8\u542F\u52A8\uFF0C\u65E0\u9700\u786E\u8BA4\uFF09",
            children: [
              /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(PlayIcon, {}),
              " ",
              svc.starting ? "\u542F\u52A8\u4E2D\u2026" : "\u624B\u52A8\u542F\u52A8"
            ]
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(StatusChip, {}),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: "pkw-search-wrap", children: [
          /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("span", { className: "pkw-search-icon", children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(SearchIcon, {}) }),
          /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("input", { className: "pkw-search", placeholder: "\u641C\u7D22\u529F\u80FD\u3001\u6807\u7B7E\u6216\u7B14\u8BB0", "aria-label": "\u641C\u7D22" })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("button", { type: "button", className: "pkw-iconbtn", title: "\u901A\u77E5\uFF08\u540E\u7EED\u63A5\u5165\uFF09", children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(BellIcon, {}) }),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(
          "button",
          {
            type: "button",
            className: "pkw-theme-btn",
            title: `\u4E3B\u9898\uFF1A${mode === "system" ? "\u8DDF\u968F\u7CFB\u7EDF" : mode === "light" ? "\u6D45\u8272" : "\u6DF1\u8272"}`,
            onClick: () => setMode(mode === "system" ? "light" : mode === "light" ? "dark" : "system"),
            children: mode === "system" ? "\u{1F313}" : mode === "light" ? "\u2600" : "\u{1F319}"
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(
          "button",
          {
            type: "button",
            className: `pkw-iconbtn${settingsOpen ? " active" : ""}`,
            title: "\u8BBE\u7F6E\uFF08\u6388\u6743 / Cookie / \u76EE\u5F55 / \u77E5\u8BC6\u5F52\u7EB3\u504F\u597D\uFF09",
            "aria-label": "\u6253\u5F00\u8BBE\u7F6E",
            onClick: () => setSettingsOpen(true),
            children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(GearIcon, {})
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("div", { className: "pkw-avatar", title: "Andy" })
      ] })
    ] }),
    svc.message ? /* @__PURE__ */ (0, import_jsx_runtime10.jsxs)("div", { className: `pkw-startbar ${svc.kind}`, role: "status", children: [
      /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("span", { children: svc.message }),
      svc.result && !svc.result.ok && svc.result.repair?.steps?.length ? /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("ol", { className: "pkw-startbar-steps", children: svc.result.repair.steps.map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("li", { children: s }, i)) }) : null,
      /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(
        "button",
        {
          type: "button",
          className: "pkw-startbar-close",
          onClick: svc.clear,
          title: "\u5173\u95ED\u63D0\u793A",
          "aria-label": "\u5173\u95ED\u63D0\u793A",
          children: "\u2715"
        }
      )
    ] }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("main", { className: "pkw-content", children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(HomeView, {}) }),
    settingsOpen ? (0, import_react_dom.createPortal)(
      // 必须带上 pkw-root + data-theme：CSS 变量（--pkw-*）定义在 .pkw-root 上，
      // Portal 到 body 后若不补这两个属性，抽屉里所有颜色/圆角/阴影会全部失效。
      /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("div", { className: "pkw-root pkw-drawer-host", "data-theme": resolved, children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("div", { className: "pkw-drawer-mask", onClick: () => setSettingsOpen(false), role: "presentation", children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)("aside", { className: "pkw-drawer", role: "dialog", "aria-label": "\u8BBE\u7F6E", onClick: (e) => e.stopPropagation(), children: /* @__PURE__ */ (0, import_jsx_runtime10.jsx)(SettingsPage, { onBack: () => setSettingsOpen(false) }) }) }) }),
      document.body
    ) : null
  ] }) });
}

// src/client/HeaderButton.tsx
var import_react11 = require("react");
var import_jsx_runtime11 = require("react/jsx-runtime");
function HeaderButton(props) {
  const [ready, setReady] = (0, import_react11.useState)(null);
  (0, import_react11.useEffect)(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const status = await fetchHostStatus();
        if (!cancelled) setReady(status.status === "ready");
      } catch {
        if (!cancelled) setReady(false);
      }
    };
    void load();
    const timer = setInterval(load, 4e3);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);
  const openQuick = typeof props.openQuick === "function" ? props.openQuick : null;
  return /* @__PURE__ */ (0, import_jsx_runtime11.jsxs)(
    "button",
    {
      type: "button",
      className: "pkw-header-btn",
      title: ready === null ? "Obsidian\u5FEB\u8BFB" : ready ? "Obsidian\u5FEB\u8BFB\uFF08\u540E\u7AEF\u5C31\u7EEA\uFF09" : "Obsidian\u5FEB\u8BFB\uFF08\u540E\u7AEF\u79BB\u7EBF\uFF09",
      onClick: () => {
        if (openQuick) {
          openQuick();
          return;
        }
        window.dispatchEvent(new CustomEvent("pkw:focus-workspace"));
        window.alert("\u8BF7\u5C55\u5F00\u53F3\u4FA7\u680F\u9009\u62E9\u300C\u5DE5\u4F5C\u53F0\u300D\u9762\u677F\uFF0C\u6216\u5728\u4F1A\u8BDD\u9876\u90E8\u6807\u7B7E\u680F\u70B9\u51FB\u300C\u5DE5\u4F5C\u53F0\u300D\u6807\u7B7E\u3002");
      },
      children: [
        /* @__PURE__ */ (0, import_jsx_runtime11.jsx)(SunIcon, {}),
        /* @__PURE__ */ (0, import_jsx_runtime11.jsx)("span", { children: "Obsidian\u5FEB\u8BFB" }),
        ready === false ? /* @__PURE__ */ (0, import_jsx_runtime11.jsx)("span", { className: "pkw-header-dot down" }) : null
      ]
    }
  );
}

// src/client/QuickPanel.tsx
var import_react12 = require("react");
var import_jsx_runtime12 = require("react/jsx-runtime");
function pad2(n) {
  return n < 10 ? `0${n}` : String(n);
}
var WEEKDAYS2 = ["\u65E5", "\u4E00", "\u4E8C", "\u4E09", "\u56DB", "\u4E94", "\u516D"];
function QuickPanel(_props) {
  const [now, setNow] = (0, import_react12.useState)(() => /* @__PURE__ */ new Date());
  const [status, setStatus] = (0, import_react12.useState)(null);
  const [reachable, setReachable] = (0, import_react12.useState)(true);
  const [restarting, setRestarting] = (0, import_react12.useState)(false);
  (0, import_react12.useEffect)(() => {
    const timer = setInterval(() => setNow(/* @__PURE__ */ new Date()), 1e3);
    return () => clearInterval(timer);
  }, []);
  (0, import_react12.useEffect)(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const next = await fetchHostStatus();
        if (!cancelled) {
          setStatus(next);
          setReachable(true);
        }
      } catch {
        if (!cancelled) setReachable(false);
      }
    };
    void load();
    const timer = setInterval(load, 3e3);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);
  const state = !reachable ? "down" : status?.status === "ready" ? "ready" : status?.status === "starting" ? "starting" : "down";
  const onRestart = async () => {
    setRestarting(true);
    try {
      await restartBackend();
    } catch {
    }
    setTimeout(() => setRestarting(false), 1200);
  };
  return /* @__PURE__ */ (0, import_jsx_runtime12.jsxs)("div", { className: "pkw-quick", children: [
    /* @__PURE__ */ (0, import_jsx_runtime12.jsxs)("div", { className: "pkw-quick-clock", children: [
      /* @__PURE__ */ (0, import_jsx_runtime12.jsxs)("span", { className: "pkw-quick-hm", children: [
        pad2(now.getHours()),
        ":",
        pad2(now.getMinutes())
      ] }),
      /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("span", { className: "pkw-quick-sec", children: pad2(now.getSeconds()) })
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime12.jsxs)("div", { className: "pkw-quick-date", children: [
      now.getFullYear(),
      " \u5E74 ",
      now.getMonth() + 1,
      " \u6708 ",
      now.getDate(),
      " \u65E5 \xB7 \u661F\u671F",
      WEEKDAYS2[now.getDay()]
    ] }),
    /* @__PURE__ */ (0, import_jsx_runtime12.jsxs)("div", { className: `pkw-quick-status st-${state}`, children: [
      /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("span", { className: "pkw-dot" }),
      /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("span", { children: state === "ready" ? `\u540E\u7AEF\u5C31\u7EEA :${status?.port ?? ""}` : state === "starting" ? "\u540E\u7AEF\u542F\u52A8\u4E2D\u2026" : "\u540E\u7AEF\u79BB\u7EBF" }),
      state !== "ready" ? /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("button", { type: "button", className: "pkw-btn subtle", onClick: onRestart, disabled: restarting, children: restarting ? "\u91CD\u542F\u4E2D\u2026" : "\u91CD\u542F" }) : null
    ] }),
    state === "down" && status?.lastError ? /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("div", { className: "pkw-quick-error", children: status.lastError }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime12.jsx)("div", { className: "pkw-quick-note", children: "\u5B8C\u6574\u529F\u80FD\uFF1A\u4F1A\u8BDD\u9876\u90E8\u6807\u7B7E\u680F \u2192\u300CObsidian\u5FEB\u8BFB\u300D" })
  ] });
}
function QuickIcon(props) {
  return /* @__PURE__ */ (0, import_jsx_runtime12.jsx)(SunIcon, { size: props?.size ?? 18 });
}

// src/client/styles.css
var styles_default = '/* ============================================================\n   Obsidian\u5FEB\u8BFB \xB7 \u5168\u7AD9\u6837\u5F0F\uFF08Fluent 2\uFF09\n   - \u989C\u8272/\u5B57\u53F7/\u5706\u89D2/\u9634\u5F71\u4E00\u5F8B\u8D70 :root \u4EE4\u724C\uFF0C\u7981\u6B62\u786C\u7F16\u7801\n   - \u7EC4\u4EF6\u89C4\u683C\u89C1 design.md\uFF1B\u9875\u9762\u9AA8\u67B6\u89C1 docs/ui-spec.md\n   - \u6697\u8272\u4E3B\u9898\u7531 [data-theme="dark"] \u8986\u76D6\u4EE4\u724C\n   ============================================================ */\n\n:root {\n  --pkw-page-bg: linear-gradient(135deg, #eef3fb 0%, #f7faff 50%, #e7effb 100%);\n  --pkw-surface: #ffffff;\n  --pkw-surface-2: #f6f9fe;\n  --pkw-border: #e4eaf3;\n  --pkw-border-strong: #cfd8e6;\n  --pkw-text: #1f2329;\n  --pkw-text-2: #5f6672;\n  --pkw-text-3: #8f96a3;\n  --pkw-accent: #3b82f6;\n  --pkw-accent-strong: #2563eb;\n  --pkw-accent-bg: rgba(59, 130, 246, 0.1);\n  --pkw-success: #2e9e5b;\n  --pkw-success-bg: rgba(46, 158, 91, 0.12);\n  --pkw-warning: #d99a1a;\n  --pkw-warning-bg: rgba(217, 154, 26, 0.12);\n  --pkw-danger: #d64550;\n  --pkw-danger-bg: rgba(214, 69, 80, 0.1);\n  --pkw-shadow: 0 2px 12px rgba(31, 60, 120, 0.06);\n  --pkw-shadow-lg: 0 8px 24px rgba(31, 60, 120, 0.1);\n  --pkw-radius: 16px;\n  --pkw-radius-s: 10px;\n  --pkw-radius-pill: 999px;\n  --pkw-font: "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", -apple-system, "PingFang SC", sans-serif;\n  --pkw-brand-grad: linear-gradient(135deg, #7aa2ff, #4f7df3);\n  --pkw-brand-shadow: 0 4px 10px rgba(79, 125, 243, 0.35);\n  --pkw-avatar-grad: linear-gradient(135deg, #bcd3ff, #7ea6f8);\n  --pkw-hero-grad: linear-gradient(180deg, rgba(16, 52, 105, 0.18) 0%, rgba(16, 52, 105, 0.5) 100%),\n    linear-gradient(160deg, #b9d7f8 0%, #dcecfc 42%, #9dc2e8 100%);\n  --pkw-on-accent: #ffffff;\n}\n\n[data-theme="dark"] {\n  --pkw-page-bg: linear-gradient(135deg, #10141b 0%, #151a23 50%, #10141b 100%);\n  --pkw-surface: #1e222c;\n  --pkw-surface-2: #1a1e27;\n  --pkw-border: #343a49;\n  --pkw-border-strong: #444c60;\n  --pkw-text: #f2f4f8;\n  --pkw-text-2: #b8bfcc;\n  --pkw-text-3: #8b93a5;\n  --pkw-accent: #479ef5;\n  --pkw-accent-strong: #6db7f7;\n  --pkw-accent-bg: rgba(71, 158, 245, 0.14);\n  --pkw-success: #6ccb5f;\n  --pkw-success-bg: rgba(108, 203, 95, 0.14);\n  --pkw-warning: #f5c232;\n  --pkw-warning-bg: rgba(245, 194, 50, 0.14);\n  --pkw-danger: #ff7b72;\n  --pkw-danger-bg: rgba(255, 123, 114, 0.12);\n  --pkw-shadow: 0 2px 12px rgba(0, 0, 0, 0.25);\n  --pkw-shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.35);\n}\n\n.pkw-root,\n.pkw-root *,\n.pkw-root *::before,\n.pkw-root *::after {\n  box-sizing: border-box;\n  font-family: var(--pkw-font);\n}\n\n/* \u5BBF\u4E3B\u6302\u8F7D\u70B9\uFF1A\u5FC5\u987B\u6491\u6EE1\u53EF\u89C6\u9AD8\u5EA6\uFF0C\u5426\u5219\u5B50\u5143\u7D20 height:100% \u4F1A\u9000\u5316\u4E3A auto */\n.pkw-mainhost {\n  height: 100%;\n  min-height: 100vh;\n  display: flex;\n  flex-direction: column;\n  min-width: 0;\n}\n\n.pkw-root.pkw-app {\n  height: 100%;\n  max-height: 100vh;\n  min-height: 0;\n  display: flex;\n  flex-direction: column;\n  background: var(--pkw-page-bg);\n  color: var(--pkw-text);\n  font-size: 14px;\n  line-height: 1.5;\n  overflow-y: auto;\n  overflow-x: hidden;\n  overscroll-behavior: contain;\n  scrollbar-gutter: stable;\n}\n\n/* ---- \u6924\u8235\u722E\u935D\u4F7A\u589D ---- */\n.pkw-topbar-brand {\n  display: flex;\n  align-items: center;\n  gap: 12px;\n  min-width: 0;\n}\n.pkw-brand-logo {\n  width: 34px;\n  height: 34px;\n  border-radius: 10px;\n  background: var(--pkw-brand-grad);\n  color: var(--pkw-on-accent);\n  font-size: 16px;\n  display: flex;\n  align-items: center;\n  justify-content: center;\n  box-shadow: var(--pkw-brand-shadow);\n  flex: none;\n}\n.pkw-topbar-brand-text h1 {\n  margin: 0;\n  font-size: 20px;\n  font-weight: 700;\n  letter-spacing: -0.01em;\n  line-height: 1.15;\n}\n.pkw-topbar-sub {\n  font-size: 10.5px;\n  color: var(--pkw-text-3);\n}\n\n/* \u8BBE\u7F6E\u62BD\u5C49 Portal \u5BBF\u4E3B\uFF08\u6302 document.body\uFF09\uFF1A\n   - \u4E0D\u53C2\u4E0E\u5E03\u5C40\uFF08\u53EA\u63D0\u4F9B .pkw-root \u7684 CSS \u53D8\u91CF\u4F5C\u7528\u57DF + data-theme\uFF09\n   - \u5FC5\u987B pointer-events:none\uFF0C\u5426\u5219\u5B83\u4F1A\u6321\u4F4F\u6574\u4E2A\u9875\u9762\uFF08\u5373\u4F7F\u89C6\u89C9\u4E0A\u662F\u900F\u660E\u7684\uFF09\n   - \u5B50\u5C42 .pkw-drawer-mask \u91CD\u65B0\u5F00\u542F pointer-events\n   - **\u9876\u8FB9\u5FC5\u987B\u907F\u5F00\u5BBF\u4E3B\u7A97\u53E3\u6807\u9898\u680F**\uFF1ADSH \u7A97\u53E3\u53F3\u4E0A\u89D2\u6709\u300C\u2014 \u25A1 \u2715\u300D\u7A97\u53E3\u63A7\u4EF6\uFF0C\n     \u82E5\u62BD\u5C49\u4ECE y=0 \u94FA\u6EE1\uFF0C\u53F3\u4E0A\u89D2\u7684\u300C\u4FDD\u5B58\u8BBE\u7F6E\u300D\u6309\u94AE\u5C31\u4F1A\u88AB\u7A97\u53E3\u63A7\u4EF6\u538B\u4F4F\u70B9\u4E0D\u5230\u3002\n     \u9876\u8FB9\u53D6 `--pkw-host-top`\uFF08\u63D2\u4EF6\u6839\u8282\u70B9\u5B9E\u9645\u9876\u90E8\u504F\u79FB\uFF0C\u7531 useHostHeight \u5199\u5165\uFF09\n     \u518D\u989D\u5916\u7559 8px \u5B89\u5168\u95F4\u8DDD\u3002 */\n.pkw-drawer-host {\n  position: fixed;\n  top: calc(var(--pkw-host-top, 0px) + 8px);\n  left: 0;\n  right: 0;\n  bottom: 0;\n  z-index: 60;\n  pointer-events: none;\n  background: transparent;\n  overflow: visible;\n  height: auto;\n  max-height: none;\n  min-height: 0;\n}\n.pkw-drawer-host .pkw-drawer-mask {\n  pointer-events: auto;\n}\n\n.pkw-drawer-mask {\n  position: absolute;\n  inset: 0;\n  z-index: 60;\n  background: rgba(10, 14, 22, 0.45);\n  display: flex;\n  justify-content: flex-end;\n}\n.pkw-drawer {\n  width: min(680px, 94vw);\n  height: 100%;\n  background: var(--pkw-surface);\n  border-left: 1px solid var(--pkw-border);\n  box-shadow: var(--pkw-shadow-lg);\n  /* \u62BD\u5C49\u81EA\u8EAB\u6EDA\u52A8\uFF0C\u4F46\u9875\u5934\uFF08\u542B\u300C\u2190 \u8FD4\u56DE\u300D\u300C\u4FDD\u5B58\u8BBE\u7F6E\u300D\uFF09\u5FC5\u987B\u5438\u9644\u5728\u9876\u90E8\u2014\u2014\n     \u5426\u5219\u5185\u5BB9\u4E00\u6EDA\uFF0C\u6309\u94AE\u5C31\u6EDA\u51FA\u53EF\u89C6\u533A\uFF0C\u7528\u6237\u4F1A\u4EE5\u4E3A\u300C\u70B9\u4E86\u6CA1\u53CD\u5E94\u300D */\n  overflow-y: auto;\n  padding: 0 18px 24px;\n  /* \u9876\u90E8\u5706\u89D2 + \u4E0E\u7A97\u53E3\u8FB9\u7F18\u7559\u767D\uFF0C\u89C6\u89C9\u4E0A\u4E0D\u8D34\u6B7B\u6807\u9898\u680F */\n  border-top-left-radius: var(--pkw-radius-s);\n}\n/* \u9875\u5934\u5438\u9644\uFF1A\u8FD4\u56DE / \u6807\u9898 / \u4FDD\u5B58 \u59CB\u7EC8\u53EF\u89C1\u53EF\u70B9 */\n.pkw-drawer .pkw-page-head {\n  position: sticky;\n  top: 0;\n  z-index: 2;\n  padding: 14px 0 10px;\n  margin: 0 -18px;\n  padding-left: 18px;\n  padding-right: 18px;\n  background: var(--pkw-surface);\n  border-bottom: 1px solid var(--pkw-border);\n  border-top-left-radius: var(--pkw-radius-s);\n}\n.pkw-drawer .pkw-page {\n  max-width: none;\n}\n\n.pkw-topbar {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 16px;\n  padding: 16px 26px 8px;\n  flex: none;\n  flex-wrap: wrap;\n  position: sticky;\n  top: 0;\n  z-index: 10;\n  background: var(--pkw-page-bg);\n  backdrop-filter: blur(8px);\n}\n.pkw-topbar-actions {\n  display: flex;\n  align-items: center;\n  gap: 10px;\n}\n/* \u5DE5\u4F5C\u53F0\u7EA7\u300C\u624B\u52A8\u542F\u52A8\u300D\u6309\u94AE\uFF080.20.0\uFF09\uFF1A\u9876\u680F\u53F3\u4E0A\u89D2\uFF0C\u5F00\u673A\u9ED8\u8BA4\u4E0D\u542F\u670D\u52A1\uFF0C\u5168\u9760\u5B83\u89E6\u53D1\u3002\n   \u4E0E\u540C\u6392\u56FE\u6807\u6309\u94AE\u5782\u76F4\u5BF9\u9F50\uFF08\u9876\u680F padding \u4E0A\u4E0B\u4E0D\u5BF9\u79F0\uFF0C\u5224\u5B9A\u4EE5\u300C\u540C\u6392\u5BF9\u9F50\u300D\u4E3A\u51C6\uFF09\u3002 */\n.pkw-start-all {\n  white-space: nowrap;\n}\n/* \u624B\u52A8\u542F\u52A8\u7ED3\u679C\u63D0\u793A\u6761\uFF1A\u4F4D\u4E8E\u9876\u680F\u4E0B\u65B9\u3001\u5185\u5BB9\u533A\u4E4B\u4E0A\uFF0C\u4E0D\u906E\u6321\u5361\u7247\u64CD\u4F5C */\n.pkw-startbar {\n  display: flex;\n  flex-direction: column;\n  gap: 6px;\n  margin: 0 20px 8px;\n  padding: 8px 34px 8px 12px;\n  border-radius: var(--pkw-radius-s);\n  border: 1px solid var(--pkw-border);\n  font-size: 12.5px;\n  line-height: 1.5;\n  position: relative;\n  color: var(--pkw-text-2);\n  background: var(--pkw-surface);\n}\n.pkw-startbar.ok {\n  color: var(--pkw-success);\n  background: var(--pkw-success-bg);\n  border-color: var(--pkw-success);\n}\n.pkw-startbar.err {\n  color: var(--pkw-danger);\n  background: var(--pkw-danger-bg);\n  border-color: var(--pkw-danger);\n}\n.pkw-startbar-steps {\n  margin: 2px 0 0;\n  padding-left: 20px;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n}\n.pkw-startbar-steps li {\n  margin: 2px 0;\n  word-break: break-all;\n}\n.pkw-startbar-close {\n  position: absolute;\n  top: 6px;\n  right: 8px;\n  border: none;\n  background: none;\n  color: var(--pkw-text-3);\n  font-size: 12px;\n  line-height: 1;\n  padding: 2px 4px;\n  cursor: pointer;\n  border-radius: 4px;\n}\n.pkw-startbar-close:hover {\n  color: var(--pkw-text);\n  background: var(--pkw-surface-2);\n}\n.pkw-search-wrap {\n  position: relative;\n  display: flex;\n  align-items: center;\n}\n.pkw-search-icon {\n  position: absolute;\n  left: 12px;\n  display: inline-flex;\n  color: var(--pkw-text-3);\n  pointer-events: none;\n}\n.pkw-search {\n  width: 260px;\n  padding: 9px 14px 9px 34px;\n  border-radius: var(--pkw-radius-pill);\n  border: 1px solid var(--pkw-border);\n  background: var(--pkw-surface);\n  color: var(--pkw-text);\n  font: inherit;\n  font-size: 12.5px;\n  outline: none;\n}\n.pkw-search:focus {\n  border-color: var(--pkw-accent);\n  box-shadow: 0 0 0 2px var(--pkw-accent-bg);\n}\n.pkw-iconbtn {\n  width: 34px;\n  height: 34px;\n  border-radius: 50%;\n  border: 1px solid var(--pkw-border);\n  background: var(--pkw-surface);\n  color: var(--pkw-text-2);\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  cursor: pointer;\n}\n.pkw-iconbtn:hover {\n  background: var(--pkw-accent-bg);\n}\n.pkw-iconbtn.active {\n  background: var(--pkw-accent-bg);\n  color: var(--pkw-accent-strong);\n}\n.pkw-theme-btn {\n  width: 34px;\n  height: 34px;\n  border-radius: 50%;\n  border: 1px solid var(--pkw-border);\n  background: var(--pkw-surface);\n  color: var(--pkw-text-2);\n  font-size: 15px;\n  cursor: pointer;\n}\n.pkw-avatar {\n  width: 34px;\n  height: 34px;\n  border-radius: 50%;\n  background: var(--pkw-avatar-grad);\n  border: 1px solid var(--pkw-border);\n}\n\n/* ---- \u5185\u5BB9\u533A\uFF08\u91CD\u6392\uFF1A\u66F4\u7D27\u51D1\u7684\u7559\u767D\uFF09 ---- */\n.pkw-content {\n  flex: 1 1 auto;\n  min-height: 0;\n  padding: 4px 20px 20px;\n}\n.pkw-home {\n  display: flex;\n  flex-direction: column;\n  gap: 12px;\n  max-width: 1320px;\n  margin: 0 auto;\n}\n\n/* ---- Hero\uFF08\u7D27\u51D1\u7248\uFF1A\u9AD8\u5EA6\u7EA6 56px\uFF1B\u65F6\u95F4\u5361\u52A0\u5BBD\u4EE5\u5BB9\u7EB3\u65E5\u671F/\u661F\u671F/\u519C\u5386\uFF09 ---- */\n.pkw-hero {\n  display: grid;\n  grid-template-columns: minmax(480px, 1.25fr) minmax(400px, 1.5fr);\n  gap: 14px;\n  align-items: stretch;\n}\n.pkw-hero-time {\n  position: relative;\n  border-radius: var(--pkw-radius-s);\n  padding: 0 22px;\n  color: var(--pkw-on-accent);\n  overflow: visible;\n  background: var(--pkw-hero-grad);\n  box-shadow: var(--pkw-shadow);\n  /* \u7528\u6237\u89C4\u683C 0.16.0\uFF1A\u9AD8\u5EA6 \xD71.5\uFF0856 \u2192 84\uFF09\uFF0C\u56FA\u5B9A\u9AD8\u5EA6\u4FDD\u8BC1\u4E24\u5361\u4E25\u683C\u7B49\u9AD8 */\n  height: 84px;\n  min-height: 84px;\n  box-sizing: border-box;\n  display: flex;\n  align-items: center;\n  gap: 22px;\n}\n/* \u65F6\u949F\uFF1A\u5DE6\uFF0C\u6700\u5927\u5316\uFF08\u5B57\u53F7\u540C\u6B65 \xD71.5\uFF1A34 \u2192 48\uFF09 */\n.pkw-hero-time-clock {\n  font-size: 48px;\n  font-weight: 300;\n  line-height: 1;\n  letter-spacing: -0.03em;\n  font-variant-numeric: tabular-nums;\n  text-shadow: 0 2px 8px rgba(16, 40, 80, 0.26);\n  white-space: nowrap;\n  flex: none;\n}\n.pkw-hero-time-sec {\n  font-size: 27px;\n  opacity: 0.85;\n}\n/* \u53F3\u4FA7\u4E24\u884C\uFF1A\u65E5\u671F+\u661F\u671F+\u519C\u5386 / \u5730\u70B9\uFF08\u5DE6\u53F3\u5E03\u5C40\u7684\u53F3\u534A\u90E8\u5206\uFF09 */\n.pkw-hero-time-side {\n  display: flex;\n  flex-direction: column;\n  align-items: flex-start;\n  justify-content: center;\n  gap: 5px;\n  min-width: 0;\n  flex: 1 1 auto;\n  overflow: visible;\n}\n.pkw-hero-time-date {\n  display: flex;\n  align-items: baseline;\n  gap: 10px;\n  font-size: 16px;\n  opacity: 1;\n  line-height: 1.35;\n  white-space: nowrap;\n  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);\n}\n.pkw-hero-time-week {\n  opacity: 1;\n}\n.pkw-hero-time-lunar {\n  opacity: 0.95;\n  padding-left: 7px;\n  border-left: 1px solid rgba(255, 255, 255, 0.35);\n}\n/* \u5730\u70B9\u6309\u94AE\uFF08\u70B9\u51FB\u53EF\u6539\uFF09 */\n.pkw-hero-city {\n  display: inline-flex;\n  align-items: center;\n  gap: 4px;\n  border: none;\n  background: rgba(255, 255, 255, 0.14);\n  color: inherit;\n  font-size: 10.5px;\n  padding: 1px 8px;\n  border-radius: var(--pkw-radius-pill);\n  cursor: pointer;\n  max-width: 100%;\n  line-height: 1.5;\n}\n.pkw-hero-city:hover {\n  background: rgba(255, 255, 255, 0.24);\n}\n.pkw-hero-city-icon {\n  font-size: 9px;\n  opacity: 0.9;\n}\n.pkw-hero-city-name {\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-hero-city-pen {\n  font-size: 9px;\n  opacity: 0.7;\n}\n/* \u5730\u70B9\u7F16\u8F91\u6001\uFF1A\u8F93\u5165\u6846 + \u5019\u9009\u4E0B\u62C9 */\n.pkw-hero-city-edit {\n  position: relative;\n  width: 100%;\n  max-width: 220px;\n}\n.pkw-hero-city-input {\n  width: 100%;\n  border: 1px solid rgba(255, 255, 255, 0.45);\n  background: rgba(255, 255, 255, 0.96);\n  color: #10233f;\n  font-size: 11px;\n  padding: 2px 7px;\n  border-radius: var(--pkw-radius-pill);\n  outline: none;\n}\n.pkw-hero-city-hint {\n  position: absolute;\n  right: 8px;\n  top: 3px;\n  font-size: 9px;\n  color: var(--pkw-text-3);\n  background: rgba(255, 255, 255, 0.96);\n}\n.pkw-hero-city-matches {\n  position: fixed;\n  z-index: 9999;\n  min-width: 150px;\n  margin-top: 3px;\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  box-shadow: var(--pkw-shadow-lg);\n  overflow: hidden;\n}\n.pkw-hero-city-item {\n  display: block;\n  width: 100%;\n  text-align: left;\n  border: none;\n  background: none;\n  color: var(--pkw-text);\n  font-size: 11.5px;\n  padding: 5px 10px;\n  cursor: pointer;\n}\n.pkw-hero-city-item:hover {\n  background: var(--pkw-accent-bg);\n  color: var(--pkw-accent-strong);\n}\n.pkw-hero-weather {\n  position: relative;\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  padding: 0 30px 0 16px;\n  box-shadow: var(--pkw-shadow);\n  display: flex;\n  flex-direction: column;\n  justify-content: center;\n  gap: 0;\n  /* \u7528\u6237\u89C4\u683C 0.16.0\uFF1A\u9AD8\u5EA6 \xD71.5\uFF0856 \u2192 84\uFF09\uFF0C\u56FA\u5B9A\u9AD8\u5EA6\u4FDD\u8BC1\u4E24\u5361\u4E25\u683C\u7B49\u9AD8 */\n  height: 84px;\n  min-height: 84px;\n  box-sizing: border-box;\n  overflow: hidden;      /* \u627F\u8F7D\u5929\u6C14\u52A8\u753B\u5C42\uFF0C\u88C1\u6389\u6EA2\u51FA */\n}\n/* \u5237\u65B0\u6309\u94AE\uFF1A\u7EDD\u5BF9\u5B9A\u4F4D\u5230\u53F3\u4E0A\u89D2\uFF0C\u4E0D\u5360\u5E03\u5C40\u9AD8\u5EA6 */\n.pkw-weather-refresh {\n  position: absolute;\n  top: 6px;\n  right: 7px;\n  border: none;\n  background: none;\n  color: var(--pkw-text-3);\n  font-size: 14px;\n  line-height: 1;\n  padding: 2px 5px;\n  cursor: pointer;\n  border-radius: 4px;\n  z-index: 3;\n}\n.pkw-weather-refresh:hover {\n  color: var(--pkw-accent-strong);\n  background: var(--pkw-surface-2);\n}\n.pkw-weather-row {\n  display: grid;\n  grid-template-columns: repeat(6, 1fr);\n  gap: 0;\n  align-items: center;\n  height: 100%;\n  position: relative;\n  z-index: 2;            /* \u6587\u5B57\u538B\u5728\u52A8\u753B\u5C42\u4E4B\u4E0A */\n}\n/* \u6587\u5B57\u80CC\u886C\uFF1A\u8BA9\u6587\u5B57\u5728\u52A8\u753B\u80CC\u666F\u4E0A\u4F9D\u7136\u6E05\u6670 */\n.pkw-weather-col::before {\n  content: "";\n  position: absolute;\n  inset: 12% -2px;\n  background: linear-gradient(180deg,\n    rgba(255, 255, 255, 0) 0%,\n    rgba(255, 255, 255, 0.72) 18%,\n    rgba(255, 255, 255, 0.82) 50%,\n    rgba(255, 255, 255, 0.72) 82%,\n    rgba(255, 255, 255, 0) 100%);\n  border-radius: 6px;\n  z-index: -1;\n  pointer-events: none;\n}\n[data-theme="dark"] .pkw-weather-col::before {\n  background: linear-gradient(180deg,\n    rgba(30, 34, 44, 0) 0%,\n    rgba(30, 34, 44, 0.78) 18%,\n    rgba(30, 34, 44, 0.88) 50%,\n    rgba(30, 34, 44, 0.78) 82%,\n    rgba(30, 34, 44, 0) 100%);\n}\n/* \u6BCF\u5929\u4E00\u5217\uFF1A\u5DE6\u53F3\u5E03\u5C40 \u2014\u2014 \u5DE6\u300C\u65E5\u671F\u300D\uFF0C\u53F3\u300C\u5929\u6C14\u63CF\u8FF0 + \u6E29\u5EA6\u300D */\n.pkw-weather-col {\n  display: flex;\n  align-items: center;\n  justify-content: center;\n  gap: 8px;\n  font-size: 14px;\n  color: var(--pkw-text-2);\n  border-left: 1px solid var(--pkw-border);\n  padding: 0 6px;\n  min-width: 0;\n  line-height: 1.25;\n  text-align: left;\n  position: relative;      /* \u4F9B ::before \u6587\u5B57\u80CC\u886C\u5B9A\u4F4D */\n  isolation: isolate;      /* \u8BA9 ::before \u7684 z-index:-1 \u53EA\u5728\u5217\u5185\u751F\u6548 */\n}\n.pkw-weather-col:first-child {\n  border-left: none;\n}\n.pkw-weather-name {\n  font-weight: 600;\n  font-size: 14px;\n  white-space: nowrap;\n  color: var(--pkw-text);\n  flex: none;\n}\n.pkw-weather-icon {\n  display: none;          /* \u7528\u6237\u8981\u6C42\uFF1A\u53BB\u6389\u56FE\u6807\uFF0C\u53EA\u7528\u6587\u5B57 */\n}\n/* \u53F3\u4FA7\uFF1A\u5929\u6C14\u63CF\u8FF0 + \u6E29\u5EA6\uFF08\u7AD6\u6392\u4E24\u884C\uFF09 */\n.pkw-weather-info {\n  display: flex;\n  flex-direction: column;\n  align-items: flex-start;\n  gap: 2px;\n  min-width: 0;\n  line-height: 1.3;\n}\n/* \u5929\u6C14\u6587\u5B57\u63CF\u8FF0\uFF08\u4E3B\uFF09\uFF1A\u591A\u4E91 / \u5C0F\u96E8 \u7B49 \u2014\u2014 \u5B8C\u6574\u663E\u793A\uFF0C\u4E0D\u622A\u65AD */\n.pkw-weather-desc {\n  font-size: 14px;\n  color: var(--pkw-text-2);\n  white-space: nowrap;\n  max-width: 100%;\n}\n.pkw-weather-temp {\n  font-variant-numeric: tabular-nums;\n  white-space: nowrap;\n  font-size: 13px;\n  color: var(--pkw-text-3);\n}\n.pkw-weather-col .pkw-weather-temp {\n  color: var(--pkw-text-3);\n}\n/* \u5929\u6C14\u5B9E\u51B5\uFF08\u4E0E\u6807\u9898\u540C\u4E00\u884C\uFF0C\u6781\u7B80\uFF09 */\n.pkw-weather-now {\n  display: flex;\n  align-items: baseline;\n  gap: 8px;\n}\n.pkw-weather-now b {\n  font-size: 15px;\n  font-variant-numeric: tabular-nums;\n  color: var(--pkw-text);\n}\n.pkw-weather-empty {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  font-size: 11px;\n  color: var(--pkw-text-3);\n}\n.pkw-weather-temp {\n  color: var(--pkw-text-3);\n}\n/* \u5929\u6C14\uFF1A\u72B6\u6001\u63D0\u793A\uFF08\u7D27\u51D1\u7248\u4FDD\u7559 stale \u6807\u8BB0\uFF0C\u5176\u4F59\u5DF2\u5408\u5E76\u5230\u4E0A\u65B9\u5B9A\u4E49\uFF09 */\n.pkw-weather-stale {\n  font-size: 10.5px;\n  color: var(--pkw-warning);\n  background: var(--pkw-warning-bg);\n  border-radius: var(--pkw-radius-pill);\n  padding: 2px 8px;\n}\n.pkw-weather-err {\n  font-size: 11px;\n  color: var(--pkw-danger);\n  word-break: break-all;\n}\n.pkw-hero-weather .pkw-weather-icon {\n  color: var(--pkw-accent);\n  display: flex;\n  align-items: center;\n  justify-content: center;\n}\n\n/* ---- \u9996\u9875\u5361\u7247\u7F51\u683C\uFF08\u91CD\u6392\uFF1A\u66F4\u7D27\u51D1\u7684\u95F4\u8DDD + \u5185\u5BB9\u533A\u81EA\u9002\u5E94\uFF09 ---- */\n.pkw-home-grid {\n  display: grid;\n  grid-template-columns: 1fr 1fr;\n  gap: 12px;\n  align-items: start;\n}\n\n/* ---- \u5361\u7247\uFF08\u6574\u4F53\u91CD\u6392\uFF1A\u66F4\u7D27\u51D1\u3001\u7559\u767D\u66F4\u5747\u5300\uFF09 ---- */\n.pkw-card {\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius);\n  padding: 12px 14px;\n  box-shadow: var(--pkw-shadow);\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n  min-width: 0;\n}\n.pkw-card-head {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n}\n.pkw-card-icon {\n  display: inline-flex;\n  color: var(--pkw-accent-strong);\n}\n.pkw-card-head h2 {\n  margin: 0;\n  font-size: 15px;\n  font-weight: 700;\n}\n.pkw-card-actions {\n  margin-left: auto;\n  display: flex;\n  align-items: center;\n  gap: 8px;\n}\n.pkw-phase-tag {\n  font-size: 10.5px;\n  color: var(--pkw-accent-strong);\n  background: var(--pkw-accent-bg);\n  border-radius: var(--pkw-radius-pill);\n  padding: 2px 8px;\n}\n/* ============================================================\n   \u6309\u94AE\u4F53\u7CFB\uFF08\u552F\u4E00\u4E8B\u5B9E\u6E90\uFF0C\u89C1 design.md \xA74.1\uFF09\n   L1 \u4E3B\u6309\u94AE .pkw-btn.primary        \u2014\u2014 \u6BCF\u4E2A\u5361\u7247/\u533A\u5757\u81F3\u591A\u4E00\u4E2A\u300C\u63D0\u4EA4/\u5F00\u59CB\u300D\u52A8\u4F5C\n   L2 \u6B21\u6309\u94AE .pkw-btn.subtle         \u2014\u2014 \u8BBE\u7F6E/\u6E05\u7406/\u5C55\u5F00\u7B49\u8F85\u52A9\u52A8\u4F5C\n   L3 \u5C0F\u53F7   .pkw-btn.sm             \u2014\u2014 \u5217\u8868\u884C\u5185\u3001\u5DE5\u5177\u680F\u5185\u7684\u7D27\u51D1\u52A8\u4F5C\n   L4 \u884C\u5185   .pkw-btn.subtle.xs      \u2014\u2014 \u4EFB\u52A1\u884C\u64CD\u4F5C\uFF08\u53D6\u6D88/\u91CD\u8BD5\uFF09\uFF0C\u6700\u5C0F\u4E00\u6863\n\n   **\u7981\u6B62\u5728\u4EFB\u4F55\u5361\u7247\u5185\u7528\u540E\u4EE3\u9009\u62E9\u5668\u6539 .pkw-btn \u7684 padding/font-size** \u2014\u2014\n   \u66FE\u56E0 .pkw-know-toolbar / .pkw-know-job-ops \u5404\u81EA\u538B\u7F29\uFF0C\u5BFC\u81F4\u540C\u4E00\u5C42\u7EA7\u6309\u94AE\u5927\u5C0F\u4E0D\u4E00\u3002\n   ============================================================ */\n.pkw-btn {\n  font: inherit;\n  font-size: 12.5px;\n  line-height: 1.4;\n  padding: 7px 14px;\n  border-radius: var(--pkw-radius-s);\n  border: 1px solid var(--pkw-border);\n  background: var(--pkw-surface);\n  color: var(--pkw-text);\n  cursor: pointer;\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  gap: 6px;\n  white-space: nowrap;\n  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;\n}\n/* L3 \u5C0F\u53F7\uFF1A\u5217\u8868/\u5DE5\u5177\u680F\u5185\u7D27\u51D1\u52A8\u4F5C */\n.pkw-btn.sm {\n  padding: 5px 10px;\n  font-size: 12px;\n  gap: 5px;\n}\n/* L4 \u884C\u5185\u6700\u5C0F\u53F7\uFF1A\u4EFB\u52A1\u884C\u64CD\u4F5C\uFF08\u53D6\u6D88/\u91CD\u8BD5\uFF09 */\n.pkw-btn.xs {\n  padding: 3px 9px;\n  font-size: 11.5px;\n  gap: 4px;\n}\n/* \u9875\u5934\u5DE5\u5177\u6309\u94AE\uFF08\u5982\u8BBE\u7F6E\u62BD\u5C49\u7684\u300C\u2190 \u8FD4\u56DE\u300D\uFF09\uFF1A\n   \u5386\u53F2\u4E0A PageShell \u7528\u4E86 .pkw-btn.toolbtn \u4F46\u4ECE\u672A\u5B9A\u4E49\u6837\u5F0F\uFF0C\n   \u5BFC\u81F4\u8FD4\u56DE\u6309\u94AE\u5916\u89C2\u4E0E\u666E\u901A\u6309\u94AE\u4E0D\u4E00\u81F4\u3002\u6B64\u5904\u8865\u9F50\u4E3A L3 \u5C0F\u53F7\u89C4\u683C\u3002 */\n.pkw-btn.toolbtn {\n  padding: 5px 10px;\n  font-size: 12px;\n  gap: 5px;\n  background: transparent;\n  color: var(--pkw-text-2);\n}\n.pkw-btn.toolbtn:hover:not(:disabled) {\n  background: var(--pkw-accent-bg);\n  border-color: var(--pkw-accent);\n  color: var(--pkw-accent-strong);\n}\n/* \u4E3B\u6309\u94AE\uFF08L1\uFF09\uFF1Aaccent \u5B9E\u5E95 */\n.pkw-btn.primary {\n  background: var(--pkw-accent);\n  border-color: var(--pkw-accent);\n  color: var(--pkw-on-accent);\n  font-weight: 500;\n}\n.pkw-btn.primary:hover:not(:disabled) {\n  background: var(--pkw-accent-strong);\n  border-color: var(--pkw-accent-strong);\n}\n/* \u6B21\u6309\u94AE\uFF08L2\uFF09\uFF1A\u900F\u660E\u5E95 + \u63CF\u8FB9 */\n.pkw-btn.subtle {\n  background: transparent;\n}\n.pkw-btn.subtle:hover:not(:disabled) {\n  background: var(--pkw-accent-bg);\n  border-color: var(--pkw-accent);\n  color: var(--pkw-accent-strong);\n}\n/* \u7834\u574F\u6027\u52A8\u4F5C */\n.pkw-btn.danger:hover:not(:disabled) {\n  background: var(--pkw-danger-bg);\n  border-color: var(--pkw-danger);\n  color: var(--pkw-danger);\n}\n.pkw-btn:disabled {\n  opacity: 0.55;\n  cursor: not-allowed;\n}\n/* \u6309\u94AE\u5185\u56FE\u6807\u7EDF\u4E00\u5C3A\u5BF8\uFF08\u907F\u514D\u5404\u5361\u7247 SVG \u5927\u5C0F\u4E0D\u4E00\uFF09 */\n.pkw-btn > svg {\n  flex: none;\n  width: 14px;\n  height: 14px;\n}\n.pkw-btn.sm > svg,\n.pkw-btn.xs > svg {\n  width: 13px;\n  height: 13px;\n}\n\n.pkw-link-empty {\n  display: flex;\n  flex-direction: column;\n  align-items: center;\n  justify-content: center;\n  gap: 8px;\n  border: 1px dashed var(--pkw-border-strong);\n  border-radius: var(--pkw-radius-s);\n  padding: 26px 16px;\n  color: var(--pkw-text-3);\n  font-size: 12.5px;\n  text-align: center;\n}\n.pkw-link-empty-icon {\n  font-size: 26px;\n  opacity: 0.6;\n}\n.pkw-link-note {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n\n.pkw-textarea,\n.pkw-input {\n  width: 100%;\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  padding: 10px 12px;\n  font: inherit;\n  font-size: 12.5px;\n  background: var(--pkw-surface-2);\n  color: var(--pkw-text);\n}\n.pkw-textarea {\n  resize: vertical;\n}\n.pkw-textarea:disabled,\n.pkw-input:disabled {\n  opacity: 0.85;\n}\n.pkw-textarea:focus,\n.pkw-input:focus {\n  outline: none;\n  border-color: var(--pkw-accent);\n  box-shadow: 0 0 0 2px var(--pkw-accent-bg);\n}\n.pkw-knowledge-bar {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  color: var(--pkw-text-3);\n}\n.pkw-preview-head {\n  font-size: 12px;\n  font-weight: 600;\n  color: var(--pkw-text-2);\n}\n.pkw-preview-title {\n  font-size: 12.5px;\n  font-weight: 600;\n}\n.pkw-preview-list {\n  margin: 0;\n  padding-left: 16px;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n}\n.pkw-preview-empty {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n\n/* ---- Dataview ---- */\n.pkw-dv-split {\n  display: grid;\n  grid-template-columns: 1.05fr 1fr;\n  gap: 12px;\n}\n.pkw-dv-builder {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-field-row {\n  display: flex;\n  align-items: center;\n  gap: 10px;\n  flex-wrap: wrap;\n}\n.pkw-field-label {\n  width: 56px;\n  flex: none;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n  white-space: nowrap;\n}\n.pkw-chips {\n  display: flex;\n  gap: 6px;\n  flex-wrap: wrap;\n}\n.pkw-chip {\n  background: var(--pkw-accent-bg);\n  color: var(--pkw-accent-strong);\n  border-radius: var(--pkw-radius-pill);\n  padding: 3px 10px;\n  font-size: 11.5px;\n  border: 1px solid transparent;\n  cursor: pointer;\n  font: inherit;\n  font-size: 11.5px;\n}\n.pkw-chip-btn {\n  cursor: pointer;\n}\n.pkw-chip-btn:hover {\n  border-color: var(--pkw-accent);\n}\n.pkw-chip-btn.sel {\n  background: var(--pkw-accent);\n  color: var(--pkw-on-accent);\n}\n.pkw-chip-add {\n  border: 1px dashed var(--pkw-border-strong);\n  border-radius: var(--pkw-radius-pill);\n  padding: 3px 10px;\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n.pkw-seg {\n  display: inline-flex;\n  align-items: stretch;\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  overflow: hidden;\n  background: var(--pkw-surface);\n  font-size: 12px;\n  line-height: 1.5;\n  flex: none;\n}\n.pkw-seg > span,\n.pkw-seg > button {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  padding: 6px 14px;\n  border: none;\n  background: transparent;\n  color: var(--pkw-text-2);\n  font: inherit;\n  font-size: 12px;\n  font-weight: 400;\n  line-height: 1.5;\n  white-space: nowrap;\n  cursor: pointer;\n  transition: background 120ms cubic-bezier(.33, 0, .15, 1),\n              color 120ms cubic-bezier(.33, 0, .15, 1);\n}\n.pkw-seg > span + span,\n.pkw-seg > span + button,\n.pkw-seg > button + span,\n.pkw-seg > button + button {\n  border-left: 1px solid var(--pkw-border);\n}\n.pkw-seg > span:hover,\n.pkw-seg > button:hover:not(:disabled) {\n  background: rgba(127, 127, 127, 0.08);\n  color: var(--pkw-text);\n}\n.pkw-seg > span.active,\n.pkw-seg > button.active {\n  background: var(--pkw-accent-bg);\n  color: var(--pkw-accent-strong);\n  font-weight: 600;\n}\n.pkw-seg > button:focus-visible {\n  outline: 2px solid var(--pkw-accent);\n  outline-offset: -2px;\n}\n.pkw-seg > button:disabled {\n  opacity: 0.6;\n  cursor: not-allowed;\n}\n@media (prefers-reduced-motion: reduce) {\n  .pkw-seg > span,\n  .pkw-seg > button {\n    transition: none;\n  }\n}\n.pkw-dv-preview {\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  background: var(--pkw-surface-2);\n  padding: 12px 14px;\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-dv-table-head {\n  display: grid;\n  grid-template-columns: 1.4fr 1fr 1fr;\n  gap: 8px;\n  font-size: 11.5px;\n  font-weight: 600;\n  color: var(--pkw-text-2);\n  border-bottom: 1px solid var(--pkw-border);\n  padding-bottom: 6px;\n}\n.pkw-dv-table {\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n  max-height: 220px;\n  overflow-y: auto;\n  overscroll-behavior: contain;\n}\n.pkw-dv-row {\n  display: grid;\n  grid-template-columns: 1.4fr 1fr 1fr;\n  gap: 8px;\n  font-size: 12px;\n  text-align: left;\n  border: none;\n  background: transparent;\n  color: var(--pkw-text-2);\n  padding: 5px 6px;\n  border-radius: 6px;\n  cursor: pointer;\n  font: inherit;\n  font-size: 12px;\n  width: 100%;\n}\n.pkw-dv-row:hover {\n  background: var(--pkw-accent-bg);\n}\n.pkw-dv-row span {\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-dv-empty {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n  padding: 10px 0;\n}\n\n/* ---- \u95BB\uFF4E\u4EA3\u7035\u6945\u5F2E\u936B\u66DF\u5BED ---- */\n.pkw-pomo {\n  display: flex;\n  flex-direction: column;\n  align-items: center;\n  gap: 8px;\n  padding: 10px 0 4px;\n}\n.pkw-pomo-time {\n  font-size: 46px;\n  font-weight: 300;\n  letter-spacing: -0.02em;\n  font-variant-numeric: tabular-nums;\n  line-height: 1.1;\n}\n.pkw-pomo-mode {\n  font-size: 12px;\n  color: var(--pkw-text-3);\n}\n.pkw-pomo-actions {\n  display: flex;\n  gap: 8px;\n  margin-top: 6px;\n  flex-wrap: wrap;\n  justify-content: center;\n}\n.pkw-pomo-stats {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n  text-align: center;\n}\n.pkw-pomo-main {\n  display: flex;\n  align-items: center;\n  gap: 20px;\n  flex-wrap: wrap;\n}\n.pkw-pomo-ring {\n  position: relative;\n  width: 132px;\n  height: 132px;\n  flex: none;\n  display: flex;\n  align-items: center;\n  justify-content: center;\n}\n.pkw-pomo-ring-text {\n  position: absolute;\n  inset: 0;\n  display: flex;\n  flex-direction: column;\n  align-items: center;\n  justify-content: center;\n  gap: 2px;\n}\n.pkw-pomo-clock {\n  font-size: 24px;\n  font-weight: 300;\n  font-variant-numeric: tabular-nums;\n  letter-spacing: -0.02em;\n  color: var(--pkw-text);\n}\n.pkw-pomo-side {\n  flex: 1;\n  min-width: 200px;\n  display: flex;\n  flex-direction: column;\n  gap: 10px;\n}\n.pkw-pomo-side .pkw-pomo-actions {\n  justify-content: flex-start;\n  margin-top: 0;\n}\n.pkw-pomo-side .pkw-pomo-stats {\n  text-align: left;\n}\n.pkw-pomo-config {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 10px 18px;\n  border-top: 1px dashed var(--pkw-border);\n  padding-top: 10px;\n}\n.pkw-pomo-field {\n  display: inline-flex;\n  align-items: center;\n  gap: 6px;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n}\n.pkw-pomo-field .pkw-input {\n  width: 64px;\n  padding: 4px 8px;\n  font-size: 12px;\n}\n.pkw-pomo-unit {\n  color: var(--pkw-text-3);\n  font-size: 11.5px;\n}\n.pkw-pomo-field input[type="checkbox"] {\n  accent-color: var(--pkw-accent);\n}\n\n.pkw-page {\n  display: flex;\n  flex-direction: column;\n  gap: 14px;\n  max-width: 1240px;\n  margin: 0 auto;\n}\n.pkw-page-head {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 12px;\n}\n.pkw-page-head-left {\n  display: flex;\n  align-items: center;\n  gap: 12px;\n}\n.pkw-page-head-left h2 {\n  margin: 0;\n  font-size: 19px;\n  font-weight: 700;\n}\n.pkw-page-sub {\n  font-size: 12px;\n  color: var(--pkw-text-3);\n}\n.pkw-page-actions {\n  display: flex;\n  gap: 8px;\n}\n\n/* ---- \u9420\u4F78\u58BD\u9424\u55D8\u3044?---- */\n.pkw-tabs {\n  display: flex;\n  gap: 6px;\n  flex-wrap: wrap;\n  border-bottom: 1px solid var(--pkw-border);\n  padding-bottom: 8px;\n}\n.pkw-tab {\n  border: none;\n  background: transparent;\n  color: var(--pkw-text-2);\n  font: inherit;\n  font-size: 12.5px;\n  padding: 6px 12px;\n  border-radius: var(--pkw-radius-s);\n  cursor: pointer;\n}\n.pkw-tab:hover {\n  background: var(--pkw-accent-bg);\n}\n.pkw-tab.active {\n  background: var(--pkw-accent);\n  color: var(--pkw-on-accent);\n}\n.pkw-section {\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius);\n  padding: 16px 18px;\n  box-shadow: var(--pkw-shadow);\n}\n.pkw-fieldrow {\n  display: flex;\n  align-items: center;\n  gap: 12px;\n  margin-bottom: 12px;\n}\n.pkw-fieldrow .pkw-field-label {\n  width: 96px;\n}\n.pkw-sensitive-badge {\n  font-size: 10.5px;\n  color: var(--pkw-warning);\n  background: var(--pkw-warning-bg);\n  border-radius: var(--pkw-radius-pill);\n  padding: 1px 6px;\n}\n.pkw-switch {\n  display: inline-flex;\n  align-items: center;\n  gap: 8px;\n  font-size: 12.5px;\n  color: var(--pkw-text-2);\n  cursor: pointer;\n}\n.pkw-switch input {\n  accent-color: var(--pkw-accent);\n}\n.pkw-hint {\n  font-size: 12px;\n  color: var(--pkw-text-3);\n}\n\n.pkw-state {\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius);\n  padding: 20px;\n  text-align: center;\n}\n.pkw-state-icon {\n  font-size: 26px;\n  margin-bottom: 8px;\n  opacity: 0.8;\n}\n.pkw-state-title {\n  font-size: 13px;\n  font-weight: 600;\n  margin-bottom: 4px;\n}\n.pkw-state-note {\n  font-size: 12px;\n  color: var(--pkw-text-3);\n}\n.pkw-state-loading {\n  display: flex;\n  align-items: center;\n  justify-content: center;\n  gap: 10px;\n  color: var(--pkw-text-2);\n  font-size: 13px;\n}\n.pkw-spinner {\n  width: 16px;\n  height: 16px;\n  border: 2px solid var(--pkw-border-strong);\n  border-top-color: var(--pkw-accent);\n  border-radius: 50%;\n  animation: pkw-spin 0.8s linear infinite;\n}\n@keyframes pkw-spin {\n  to { transform: rotate(360deg); }\n}\n.pkw-state-error {\n  color: var(--pkw-danger);\n  border-color: var(--pkw-danger);\n}\n.pkw-state-success {\n  color: var(--pkw-success);\n  border-color: var(--pkw-success);\n}\n\n/* ---- \u95BB\u6A3F\u57D6\u9227\uE0FF\u6D47\u934F\u5C84\u5D36?---- */\n.pkw-statuschip {\n  display: inline-flex;\n  align-items: center;\n  gap: 8px;\n  padding: 5px 12px;\n  border-radius: var(--pkw-radius-pill);\n  font-size: 11.5px;\n  border: 1px solid var(--pkw-border);\n  background: var(--pkw-surface);\n}\n.pkw-statuschip.st-ready { color: var(--pkw-success); }\n.pkw-statuschip.st-starting { color: var(--pkw-accent-strong); }\n.pkw-statuschip.st-down { color: var(--pkw-danger); }\n.pkw-dot {\n  width: 7px;\n  height: 7px;\n  border-radius: 50%;\n  background: currentColor;\n}\n.pkw-linkbtn {\n  border: none;\n  background: transparent;\n  color: inherit;\n  font: inherit;\n  font-size: 11.5px;\n  text-decoration: underline;\n  cursor: pointer;\n  padding: 0;\n}\n\n.pkw-cfgchips {\n  display: flex;\n  gap: 6px;\n  flex-wrap: wrap;\n}\n.pkw-cfgchip {\n  border: none;\n  cursor: pointer;\n  font: inherit;\n}\n.pkw-tst {\n  display: inline-flex;\n  align-items: center;\n  border-radius: var(--pkw-radius-pill);\n  padding: 3px 10px;\n  font-size: 11.5px;\n  white-space: nowrap;\n}\n.pkw-tst.ok { background: var(--pkw-success-bg); color: var(--pkw-success); }\n.pkw-tst.warn { background: var(--pkw-warning-bg); color: var(--pkw-warning); }\n.pkw-tst.err { background: var(--pkw-danger-bg); color: var(--pkw-danger); }\n.pkw-tst.unset { background: rgba(127, 127, 127, 0.1); color: var(--pkw-text-3); }\n.pkw-tst.run { background: var(--pkw-accent-bg); color: var(--pkw-accent-strong); }\n.pkw-link-input {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-link-input .pkw-btn {\n  align-self: flex-end;\n}\n.pkw-link-notice {\n  font-size: 12px;\n  color: var(--pkw-text-2);\n  background: var(--pkw-accent-bg);\n  border-radius: var(--pkw-radius-s);\n  padding: 6px 10px;\n}\n.pkw-link-counts {\n  display: flex;\n  gap: 8px;\n  flex-wrap: wrap;\n}\n.pkw-tasklist {\n  display: flex;\n  flex-direction: column;\n  gap: 6px;\n  max-height: 340px;\n  overflow-y: auto;\n  overscroll-behavior: contain;\n}\n.pkw-taskrow {\n  display: flex;\n  align-items: flex-start;\n  gap: 8px;\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  padding: 8px 10px;\n  cursor: pointer;\n  background: var(--pkw-surface-2);\n}\n.pkw-taskrow:hover {\n  border-color: var(--pkw-accent);\n}\n.pkw-taskrow-icon {\n  flex: none;\n  font-size: 14px;\n  line-height: 1.4;\n}\n.pkw-taskrow .pkw-tst {\n  flex: none;\n}\n.pkw-taskrow-main {\n  flex: 1;\n  min-width: 0;\n}\n.pkw-taskrow-title {\n  font-size: 12.5px;\n  font-weight: 600;\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-taskrow-sub {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n  margin-top: 2px;\n}\n.pkw-taskrow-err {\n  color: var(--pkw-danger);\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-taskrow-tags {\n  display: flex;\n  gap: 4px;\n  flex-wrap: wrap;\n  margin-top: 4px;\n}\n.pkw-taskrow-tags .pkw-chip {\n  font-size: 10.5px;\n  padding: 1px 7px;\n}\n.pkw-taskrow-acts {\n  display: flex;\n  gap: 4px;\n  flex: none;\n  flex-wrap: wrap;\n  justify-content: flex-end;\n}\n.pkw-detail-head {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 10px;\n  margin-bottom: 8px;\n}\n.pkw-detail-head h3 {\n  margin: 0;\n  font-size: 15px;\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-detail-meta {\n  display: flex;\n  align-items: center;\n  gap: 10px;\n  flex-wrap: wrap;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n  margin-bottom: 6px;\n}\n.pkw-detail-url {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n  word-break: break-all;\n  margin-bottom: 6px;\n}\n.pkw-detail-note {\n  font-size: 12px;\n  color: var(--pkw-success);\n  margin-bottom: 6px;\n  word-break: break-all;\n}\n.pkw-detail-err {\n  font-size: 12px;\n  color: var(--pkw-danger);\n  margin-bottom: 6px;\n  word-break: break-all;\n}\n.pkw-detail-logs {\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n  margin-top: 10px;\n}\n.pkw-detail-log {\n  display: flex;\n  gap: 8px;\n  font-size: 11.5px;\n  font-family: Consolas, "Courier New", monospace;\n  background: var(--pkw-surface-2);\n  border-radius: 6px;\n  padding: 5px 8px;\n}\n.pkw-log-ts {\n  color: var(--pkw-text-3);\n  flex: none;\n}\n.pkw-log-lv {\n  flex: none;\n  font-weight: 700;\n}\n.pkw-log-lv.info { color: var(--pkw-accent-strong); }\n.pkw-log-lv.warn { color: var(--pkw-warning); }\n.pkw-log-lv.error { color: var(--pkw-danger); }\n.pkw-log-msg {\n  color: var(--pkw-text-2);\n  word-break: break-all;\n}\n\n.pkw-know-input-zone {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-know-preview-zone {\n  border-top: 1px dashed var(--pkw-border);\n  padding-top: 10px;\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-know-organizing {\n  margin-left: 10px;\n  font-size: 11.5px;\n  color: var(--pkw-accent-strong);\n  animation: pkw-pulse 1.2s ease-in-out infinite;\n}\n@keyframes pkw-pulse {\n  0%, 100% { opacity: 0.5; }\n  50% { opacity: 1; }\n}\n.pkw-know-prev-label {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n.pkw-know-hint {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n.pkw-knowledge-urlrow {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n}\n.pkw-knowledge-urlrow .pkw-input {\n  flex: 1;\n  min-width: 0;\n}\n.pkw-know-count {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n.pkw-know-md {\n  font-size: 12px;\n  font-family: Consolas, "Courier New", monospace;\n  white-space: pre;\n  overflow: auto;\n}\n.pkw-know-actions {\n  display: flex;\n  align-items: center;\n  gap: 10px;\n  flex-wrap: wrap;\n}\n.pkw-know-notice {\n  font-size: 11.5px;\n  color: var(--pkw-danger);\n}\n/* \u64CD\u4F5C\u6210\u529F\u63D0\u793A\uFF08\u5982\u300C\u5DF2\u9009\u62E9 N \u7BC7\u7B14\u8BB0\u300D\uFF09\uFF1A\u7EFF\u8272 + \u8F7B\u5E95\u8272\uFF0C\u907F\u514D\u88AB\u8BEF\u8BA4\u4E3A\u62A5\u9519 */\n.pkw-know-notice.ok {\n  color: var(--pkw-success);\n  background: var(--pkw-success-bg);\n  border-radius: var(--pkw-radius-s);\n  padding: 4px 8px;\n  font-weight: 500;\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u7D27\u51D1\u6392\u7248\uFF08\u7528\u6237\u89C4\u683C\uFF1A\u8282\u7701\u754C\u9762\u7A7A\u95F4\uFF09 ---- */\n.pkw-know-ta {\n  min-height: 68px !important;\n  max-height: 160px;\n}\n.pkw-know-toolbar {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  flex-wrap: wrap;\n  margin: 6px 0 4px;\n}\n/* \u5DE5\u5177\u680F\u5185\u7684\u6309\u94AE\u4E0D\u518D\u5355\u72EC\u538B\u7F29\u5B57\u53F7/\u5185\u8FB9\u8DDD\uFF08\u7EDF\u4E00\u8D70 .pkw-btn.sm\uFF0C\u89C1 design.md \xA74.1\uFF09 */\n.pkw-know-start {\n  margin-left: auto;\n}\n.pkw-know-selcount {\n  font-size: 11px;\n  color: var(--pkw-text-3);\n}\n.pkw-know-quick-label {\n  font-size: 11px;\n  color: var(--pkw-text-3);\n  margin-left: 4px;\n}\n.pkw-know-notice {\n  font-size: 11px;\n  color: var(--pkw-danger);\n  margin: 2px 0;\n}\n.pkw-know-job {\n  padding: 6px 9px;\n  margin-bottom: 5px;\n}\n.pkw-know-job-row {\n  gap: 6px;\n}\n.pkw-know-status {\n  padding: 1px 7px;\n  font-size: 10.5px;\n}\n.pkw-know-job-mode,\n.pkw-know-job-note-count {\n  font-size: 11px;\n}\n.pkw-know-job-time {\n  font-size: 10.5px;\n}\n.pkw-know-job-stage {\n  gap: 6px;\n  font-size: 11px;\n  margin-top: 3px;\n}\n.pkw-know-stage-text {\n  flex: none;\n  max-width: 130px;\n  overflow: hidden;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n.pkw-know-elapsed {\n  flex: none;\n  font-size: 10.5px;\n  color: var(--pkw-text-3);\n  font-variant-numeric: tabular-nums;\n}\n.pkw-know-job-outputs {\n  gap: 5px;\n  margin-top: 3px;\n}\n.pkw-know-out-link {\n  font-size: 11px;\n}\n.pkw-know-job-ops {\n  margin-top: 3px;\n  gap: 5px;\n  align-items: center;\n}\n/* \u4EFB\u52A1\u884C\u64CD\u4F5C\u6309\u94AE\u7EDF\u4E00\u8D70 .pkw-btn.xs\uFF08\u89C1 design.md \xA74.1\uFF09\uFF0C\u6B64\u5904\u4E0D\u518D\u538B\u7F29 */\n.pkw-know-done-time {\n  font-size: 10.5px;\n  color: var(--pkw-text-3);\n  font-variant-numeric: tabular-nums;\n}\n.pkw-know-jobs {\n  margin-top: 8px;\n  padding-top: 6px;\n}\n.pkw-know-jobs-head {\n  font-size: 11.5px;\n  margin-bottom: 4px;\n}\n\n/* \u624B\u52A8\u542F\u52A8\u5931\u8D25\u65F6\u7684\u300C\u50BB\u74DC\u6B65\u9AA4\u300D\uFF08\u540E\u7AEF repair_hint \u8F93\u51FA\uFF09 */\n.pkw-link-repair {\n  margin: 6px 0 0;\n  padding-left: 20px;\n  font-size: 11.5px;\n  line-height: 1.6;\n  color: var(--pkw-text-2);\n  background: var(--pkw-warning-bg);\n  border-radius: var(--pkw-radius-s);\n  padding: 8px 12px 8px 28px;\n}\n.pkw-link-repair li {\n  margin: 2px 0;\n  word-break: break-all;\n}\n\n/* ============================================================\n   \u5929\u6C14\u52A8\u753B\u5C42\uFF08\u58A8\u8FF9\u5929\u6C14\u98CE\u683C\uFF0C\u7EAF CSS\uFF0C\u65E0\u56FE\u7247/\u65E0\u4F9D\u8D56\uFF09\n   - \u7531 WeatherAnim \u7EC4\u4EF6\u6839\u636E\u300C\u4ECA\u5929\u7684 icon\u300D\u6302\u8F7D\n   - \u52A8\u753B\u5C42 z-index:1\uFF0C\u6587\u5B57\u5C42 z-index:2\uFF0C\u4E92\u4E0D\u906E\u6321\n   - \u5C0A\u91CD prefers-reduced-motion\uFF1A\u7528\u6237\u5173\u95ED\u52A8\u6548\u65F6\u5168\u90E8\u9759\u6B62\n   ============================================================ */\n.pkw-wx {\n  position: absolute;\n  inset: 0;\n  z-index: 1;\n  pointer-events: none;\n  overflow: hidden;\n  border-radius: inherit;\n  /* \u9876\u90E8/\u5E95\u90E8\u6DE1\u51FA\uFF0C\u907F\u514D\u52A8\u753B\u538B\u4F4F\u6587\u5B57\u4E0E\u5361\u7247\u8FB9\u7F18 */\n  -webkit-mask: linear-gradient(180deg, rgba(0,0,0,0.25) 0%, #000 22%, #000 72%, rgba(0,0,0,0.2) 100%);\n  mask: linear-gradient(180deg, rgba(0,0,0,0.25) 0%, #000 22%, #000 72%, rgba(0,0,0,0.2) 100%);\n}\n\n/* ---- \u901A\u7528\uFF1A\u4E91\u6735 ---- */\n.pkw-wx-cloud {\n  position: absolute;\n  background: linear-gradient(170deg, #ffffff 0%, #e8eef8 60%, #d5e0f0 100%);\n  border-radius: 50%;\n  box-shadow: 0 4px 14px rgba(70, 100, 150, 0.22), inset 0 -2px 6px rgba(150, 175, 210, 0.35);\n  opacity: 0;\n  animation: pkw-wx-drift linear infinite;\n}\n.pkw-wx-cloud::before,\n.pkw-wx-cloud::after {\n  content: "";\n  position: absolute;\n  background: inherit;\n  border-radius: 50%;\n  box-shadow: inherit;\n}\n.pkw-wx-cloud::before {\n  width: 66%;\n  height: 66%;\n  left: -24%;\n  top: 20%;\n}\n.pkw-wx-cloud::after {\n  width: 78%;\n  height: 78%;\n  right: -22%;\n  top: 8%;\n}\n@keyframes pkw-wx-drift {\n  0%   { transform: translate3d(-18%, 0, 0) scale(1); opacity: 0; }\n  12%  { opacity: 1; }\n  50%  { transform: translate3d(0, -3px, 0) scale(1.05); opacity: 1; }\n  88%  { opacity: 1; }\n  100% { transform: translate3d(18%, 0, 0) scale(1); opacity: 0; }\n}\n\n/* ---- \u6674\uFF1A\u592A\u9633 + \u5149\u8292\uFF08\u7F6E\u4E8E\u5361\u7247\u53F3\u5916\u4FA7\uFF0C\u4E0D\u538B\u6587\u5B57\uFF09 ---- */\n.pkw-wx-sun {\n  position: absolute;\n  right: -14px;\n  top: 50%;\n  width: 62px;\n  height: 62px;\n  margin-top: -31px;\n  border-radius: 50%;\n  background: radial-gradient(circle at 38% 34%, #fffbe0 0%, #ffdc7a 38%, #ffbc38 74%, #ff9d10 100%);\n  box-shadow: 0 0 26px rgba(255, 185, 55, 0.8), 0 0 52px rgba(255, 200, 90, 0.45);\n  animation: pkw-wx-pulse 3.6s ease-in-out infinite;\n  opacity: 0.92;\n}\n.pkw-wx-rays {\n  position: absolute;\n  right: -14px;\n  top: 50%;\n  width: 62px;\n  height: 62px;\n  margin-top: -31px;\n  animation: pkw-wx-spin 22s linear infinite;\n  opacity: 0.9;\n}\n.pkw-wx-rays::before {\n  content: "";\n  position: absolute;\n  inset: -13px;\n  border-radius: 50%;\n  background: repeating-conic-gradient(\n    from 0deg,\n    rgba(255, 200, 70, 0.65) 0deg 6deg,\n    transparent 6deg 30deg\n  );\n  -webkit-mask: radial-gradient(circle, transparent 52%, #000 56%, #000 76%, transparent 80%);\n  mask: radial-gradient(circle, transparent 52%, #000 56%, #000 76%, transparent 80%);\n}\n@keyframes pkw-wx-pulse {\n  0%, 100% { transform: scale(1); box-shadow: 0 0 26px rgba(255, 185, 55, 0.8), 0 0 52px rgba(255, 200, 90, 0.45); }\n  50%      { transform: scale(1.07); box-shadow: 0 0 34px rgba(255, 190, 60, 0.95), 0 0 66px rgba(255, 205, 95, 0.55); }\n}\n@keyframes pkw-wx-spin {\n  from { transform: rotate(0deg); }\n  to   { transform: rotate(360deg); }\n}\n\n/* ---- \u96E8\u4E1D\uFF08\u52A0\u7C97\u52A0\u957F\uFF0C\u660E\u663E\u53EF\u89C1\uFF09 ---- */\n.pkw-wx-drop {\n  position: absolute;\n  top: -20px;\n  width: 2px;\n  height: 20px;\n  border-radius: 1px;\n  background: linear-gradient(180deg,\n    rgba(90, 155, 225, 0) 0%,\n    rgba(90, 155, 225, 0.85) 40%,\n    rgba(60, 125, 205, 1) 100%);\n  box-shadow: 0 0 3px rgba(100, 160, 230, 0.55);\n  opacity: 0;\n  animation: pkw-wx-fall linear infinite;\n}\n@keyframes pkw-wx-fall {\n  0%   { transform: translate3d(0, -14px, 0); opacity: 0; }\n  8%   { opacity: 1; }\n  92%  { opacity: 1; }\n  100% { transform: translate3d(-9px, 120px, 0); opacity: 0; }\n}\n\n/* ---- \u96EA\u82B1\uFF08\u52A0\u5927 + \u53EF\u89C1\u5149\u6655\uFF09 ---- */\n.pkw-wx-flake {\n  position: absolute;\n  top: -14px;\n  width: 7px;\n  height: 7px;\n  border-radius: 50%;\n  background: #ffffff;\n  box-shadow: 0 0 7px rgba(210, 232, 255, 1), 0 0 14px rgba(180, 215, 250, 0.7);\n  opacity: 0;\n  animation: pkw-wx-snowfall linear infinite;\n}\n@keyframes pkw-wx-snowfall {\n  0%   { transform: translate3d(0, -14px, 0) scale(0.8); opacity: 0; }\n  12%  { opacity: 1; }\n  88%  { opacity: 1; }\n  100% { transform: translate3d(14px, 120px, 0) scale(1.1); opacity: 0; }\n}\n\n/* ---- \u96FE\uFF1A\u6A2A\u5411\u98D8\u5E26\uFF08\u66F4\u660E\u663E\uFF09 ---- */\n.pkw-wx-fog {\n  position: absolute;\n  left: -30%;\n  height: 12px;\n  width: 160%;\n  border-radius: 50%;\n  background: linear-gradient(90deg,\n    rgba(255, 255, 255, 0) 0%,\n    rgba(255, 255, 255, 0.85) 25%,\n    rgba(255, 255, 255, 0.95) 50%,\n    rgba(255, 255, 255, 0.85) 75%,\n    rgba(255, 255, 255, 0) 100%);\n  filter: blur(4px);\n  animation: pkw-wx-fogmove ease-in-out infinite alternate;\n}\n@keyframes pkw-wx-fogmove {\n  from { transform: translate3d(-10%, 0, 0); opacity: 0.5; }\n  to   { transform: translate3d(10%, 0, 0); opacity: 0.95; }\n}\n\n/* ---- \u96F7\u7535\u95EA\u5149 ---- */\n.pkw-wx-flash {\n  position: absolute;\n  inset: 0;\n  background: radial-gradient(circle at 62% 32%, rgba(255, 255, 255, 0.95), rgba(255, 255, 255, 0) 62%);\n  opacity: 0;\n  animation: pkw-wx-lightning 6.5s ease-in-out infinite;\n}\n@keyframes pkw-wx-lightning {\n  0%, 88%, 100% { opacity: 0; }\n  89%  { opacity: 0.9; }\n  90%  { opacity: 0.12; }\n  91%  { opacity: 0.75; }\n  93%  { opacity: 0; }\n}\n\n/* ---- \u80CC\u666F\u8272\u8C03\uFF08\u6309\u5929\u6C14\u7C7B\u578B\u5FAE\u8C03\uFF0C\u4FDD\u6301\u5361\u7247\u89C2\u611F\u7EDF\u4E00\uFF09 ---- */\n.pkw-hero-weather[data-wx="clear"]         { background: linear-gradient(160deg, #ffffff 0%, #fff8e8 100%); }\n.pkw-hero-weather[data-wx="mainly-clear"]  { background: linear-gradient(160deg, #ffffff 0%, #fffaf0 100%); }\n.pkw-hero-weather[data-wx="partly-cloudy"] { background: linear-gradient(160deg, #ffffff 0%, #f4f8ff 100%); }\n.pkw-hero-weather[data-wx="overcast"]      { background: linear-gradient(160deg, #ffffff 0%, #eef2f7 100%); }\n.pkw-hero-weather[data-wx="fog"]           { background: linear-gradient(160deg, #ffffff 0%, #f0f3f6 100%); }\n.pkw-hero-weather[data-wx="drizzle"],\n.pkw-hero-weather[data-wx="rain"]          { background: linear-gradient(160deg, #ffffff 0%, #eef4fb 100%); }\n.pkw-hero-weather[data-wx="snow"],\n.pkw-hero-weather[data-wx="snow-showers"]  { background: linear-gradient(160deg, #ffffff 0%, #f2f7fd 100%); }\n.pkw-hero-weather[data-wx="thunder"]       { background: linear-gradient(160deg, #ffffff 0%, #eaeff7 100%); }\n\n/* \u6697\u8272\u4E3B\u9898\uFF1A\u52A8\u753B\u5143\u7D20\u964D\u4EAE\uFF0C\u907F\u514D\u523A\u773C */\n[data-theme="dark"] .pkw-wx-cloud {\n  background: radial-gradient(circle at 35% 35%, rgba(150, 170, 200, 0.5), rgba(90, 110, 145, 0.42));\n  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.35);\n}\n[data-theme="dark"] .pkw-wx-sun {\n  background: radial-gradient(circle at 38% 34%, #ffe9a8 0%, #f5c14e 45%, #d99b1c 100%);\n  box-shadow: 0 0 20px rgba(220, 170, 60, 0.5);\n}\n[data-theme="dark"] .pkw-wx-fog {\n  background: linear-gradient(90deg, rgba(160,180,205,0) 0%, rgba(160,180,205,0.3) 50%, rgba(160,180,205,0) 100%);\n}\n[data-theme="dark"] .pkw-hero-weather[data-wx] { background: var(--pkw-surface); }\n\n/* \u65E0\u969C\u788D\uFF1A\u7528\u6237\u8981\u6C42\u51CF\u5C11\u52A8\u6548\u65F6\u5168\u90E8\u9759\u6B62 */\n@media (prefers-reduced-motion: reduce) {\n  .pkw-wx-cloud,\n  .pkw-wx-sun,\n  .pkw-wx-rays,\n  .pkw-wx-drop,\n  .pkw-wx-flake,\n  .pkw-wx-fog,\n  .pkw-wx-flash {\n    animation: none !important;\n    opacity: 0.5;\n  }\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u5185\u8054\u8BBE\u7F6E\uFF08\u6574\u7406\u6A21\u5F0F / \u53D1\u6563\u6DF1\u5EA6\uFF09 ---- */\n.pkw-know-cfg {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  flex-wrap: wrap;\n  margin: 4px 0 2px;\n}\n.pkw-know-cfg-label {\n  font-size: 11px;\n  color: var(--pkw-text-3);\n}\n.pkw-know-cfg .pkw-seg {\n  font-size: 11.5px;\n}\n.pkw-know-cfg .pkw-seg > button {\n  padding: 4px 10px;\n  font-size: 11.5px;\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u7B14\u8BB0\u9009\u62E9\u6761 + \u5DF2\u9009 chips ---- */\n.pkw-know-notebar {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  margin: 8px 0;\n}\n.pkw-know-selcount {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n.pkw-know-sel {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 6px;\n  margin: 4px 0 8px;\n}\n.pkw-know-chip {\n  display: inline-flex;\n  align-items: center;\n  gap: 4px;\n  background: var(--pkw-accent-bg);\n  color: var(--pkw-accent-strong);\n  border-radius: var(--pkw-radius-pill);\n  padding: 2px 8px;\n  font-size: 11.5px;\n}\n.pkw-know-chip-x {\n  border: none;\n  background: none;\n  color: inherit;\n  cursor: pointer;\n  font-size: 11px;\n  padding: 0 2px;\n  line-height: 1;\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u5FEB\u6377\u6574\u7406 ---- */\n.pkw-know-quick {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  flex-wrap: wrap;\n  margin: 6px 0;\n}\n.pkw-know-quick-label {\n  font-size: 11.5px;\n  color: var(--pkw-text-3);\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u4EFB\u52A1\u5217\u8868 ---- */\n.pkw-know-jobs {\n  margin-top: 10px;\n  border-top: 1px solid var(--pkw-border);\n  padding-top: 8px;\n}\n.pkw-know-jobs-head {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  font-size: 12px;\n  font-weight: 600;\n  color: var(--pkw-text-2);\n  margin-bottom: 6px;\n}\n.pkw-know-job {\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  padding: 8px 10px;\n  margin-bottom: 6px;\n  background: var(--pkw-surface-2);\n}\n.pkw-know-job-row {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  flex-wrap: wrap;\n}\n.pkw-know-status {\n  display: inline-block;\n  border-radius: var(--pkw-radius-pill);\n  padding: 2px 8px;\n  font-size: 11px;\n  font-weight: 600;\n}\n.pkw-know-status.wait { background: var(--pkw-surface); color: var(--pkw-text-3); border: 1px solid var(--pkw-border); }\n.pkw-know-status.run  { background: var(--pkw-accent-bg); color: var(--pkw-accent-strong); }\n.pkw-know-status.ok   { background: var(--pkw-success-bg); color: var(--pkw-success); }\n.pkw-know-status.warn { background: var(--pkw-warning-bg); color: var(--pkw-warning); }\n.pkw-know-status.err  { background: var(--pkw-danger-bg); color: var(--pkw-danger); }\n.pkw-know-job-mode { font-size: 11.5px; color: var(--pkw-text-2); }\n.pkw-know-job-note-count { font-size: 11.5px; color: var(--pkw-text-3); }\n.pkw-know-job-time { font-size: 11px; color: var(--pkw-text-3); margin-left: auto; }\n.pkw-know-job-stage {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  font-size: 11.5px;\n  color: var(--pkw-text-2);\n  margin-top: 4px;\n}\n.pkw-know-progress-bar {\n  flex: 1;\n  height: 4px;\n  background: var(--pkw-border);\n  border-radius: 2px;\n  overflow: hidden;\n}\n.pkw-know-progress-bar > span {\n  display: block;\n  height: 100%;\n  background: var(--pkw-accent);\n  border-radius: 2px;\n  transition: width 0.4s ease;\n}\n.pkw-know-job-outputs {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 6px;\n  margin-top: 4px;\n}\n.pkw-know-out { font-size: 11.5px; }\n.pkw-know-out.ok .pkw-know-out-link {\n  color: var(--pkw-accent-strong);\n  background: none;\n  border: none;\n  cursor: pointer;\n  padding: 0;\n  font-size: 11.5px;\n  text-decoration: underline;\n}\n.pkw-know-out.err { color: var(--pkw-danger); }\n.pkw-know-job-err {\n  font-size: 11px;\n  color: var(--pkw-danger);\n  margin-top: 4px;\n  word-break: break-all;\n}\n.pkw-know-job-ops {\n  display: flex;\n  gap: 6px;\n  margin-top: 4px;\n}\n\n/* ---- \u77E5\u8BC6\u5F52\u7EB3\uFF1A\u7B14\u8BB0\u9009\u62E9\u5F39\u7A97 ---- */\n.pkw-modal-mask {\n  position: fixed;\n  inset: 0;\n  z-index: 100;\n  background: rgba(10, 14, 22, 0.45);\n  display: flex;\n  align-items: center;\n  justify-content: center;\n}\n.pkw-modal {\n  width: min(720px, 92vw);\n  max-height: 80vh;\n  background: var(--pkw-surface);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  box-shadow: var(--pkw-shadow-lg);\n  display: flex;\n  flex-direction: column;\n  overflow: hidden;\n}\n.pkw-modal-head {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  padding: 12px 16px;\n  font-size: 14px;\n  font-weight: 600;\n  color: var(--pkw-text);\n  border-bottom: 1px solid var(--pkw-border);\n}\n.pkw-np-filters {\n  display: flex;\n  gap: 6px;\n  flex-wrap: wrap;\n  padding: 10px 16px;\n}\n.pkw-np-filters .pkw-input { flex: 1; min-width: 100px; font-size: 12px; }\n.pkw-np-list {\n  flex: 1;\n  overflow-y: auto;\n  padding: 0 16px;\n  min-height: 200px;\n}\n.pkw-np-row {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  padding: 5px 0;\n  border-bottom: 1px solid var(--pkw-border);\n  font-size: 12px;\n  cursor: pointer;\n}\n.pkw-np-row:hover { background: var(--pkw-surface-2); }\n.pkw-np-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--pkw-text); }\n.pkw-np-folder { font-size: 11px; color: var(--pkw-text-3); max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n.pkw-np-src { font-size: 11px; border-radius: var(--pkw-radius-pill); padding: 1px 6px; flex: none; }\n.pkw-np-src.yes { background: var(--pkw-success-bg); color: var(--pkw-success); }\n.pkw-np-src.no  { background: var(--pkw-surface); color: var(--pkw-text-3); border: 1px solid var(--pkw-border); }\n.pkw-np-date { font-size: 11px; color: var(--pkw-text-3); flex: none; }\n.pkw-np-empty { padding: 20px; text-align: center; color: var(--pkw-text-3); font-size: 12px; }\n.pkw-np-foot {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  padding: 10px 16px;\n  border-top: 1px solid var(--pkw-border);\n}\n.pkw-np-count { flex: 1; text-align: right; font-size: 11.5px; color: var(--pkw-text-3); }\n.pkw-quick-meta {\n  padding: 8px 16px;\n  font-size: 12px;\n  color: var(--pkw-text-2);\n  border-bottom: 1px solid var(--pkw-border);\n}\n.pkw-know-actions {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n}\n.pkw-know-actions .pkw-btn.primary {\n  align-self: flex-end;\n}\n.pkw-know-written {\n  display: flex;\n  align-items: center;\n  gap: 10px;\n  flex-wrap: wrap;\n  font-size: 12.5px;\n  color: var(--pkw-success);\n}\n.pkw-know-path {\n  font-family: Consolas, "Courier New", monospace;\n  font-size: 11.5px;\n  word-break: break-all;\n}\n.pkw-know-preview-row {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 10px;\n}\n\n.pkw-cf-zone {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  padding: 12px 14px;\n  background: var(--pkw-surface-2);\n}\n.pkw-cf-row {\n  display: flex;\n  align-items: center;\n  gap: 8px;\n  flex-wrap: wrap;\n}\n.pkw-cf-type {\n  width: 68px;\n  flex: none;\n  font-size: 12px;\n  font-weight: 600;\n  color: var(--pkw-text-2);\n  white-space: nowrap;\n}\n.pkw-cf-mode {\n  width: auto;\n  flex: none;\n  padding: 5px 8px;\n  font-size: 12px;\n}\n.pkw-cf-val {\n  flex: 1;\n  min-width: 120px;\n  padding: 5px 8px;\n  font-size: 12px;\n}\n.pkw-cf-date {\n  width: 140px;\n  padding: 5px 8px;\n  font-size: 12px;\n}\n.pkw-cf-sep {\n  color: var(--pkw-text-3);\n}\n.pkw-cf-chips {\n  flex: 1;\n  min-width: 180px;\n}\n.pkw-cf-add {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  flex-wrap: wrap;\n}\n.pkw-cf-add-label {\n  color: var(--pkw-text-3);\n  cursor: default;\n}\n.pkw-know-result {\n  border-radius: var(--pkw-radius-s);\n  padding: 10px 14px;\n  flex-direction: row;\n  flex-wrap: wrap;\n  align-items: center;\n  text-align: left;\n}\n.pkw-know-result.ok {\n  background: var(--pkw-success-bg);\n  border-color: var(--pkw-success);\n  color: var(--pkw-success);\n}\n.pkw-know-result.err {\n  background: var(--pkw-danger-bg);\n  border-color: var(--pkw-danger);\n  color: var(--pkw-danger);\n}\n\n@media (max-width: 1100px) {\n  .pkw-hero,\n  .pkw-home-grid,\n  .pkw-dv-split {\n    grid-template-columns: 1fr;\n  }\n}\n@media (max-width: 820px) {\n  .pkw-topbar-brand-text h1 { font-size: 16px; }\n  .pkw-search { width: 160px; }\n}\n\n.pkw-field-label-help {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  flex-wrap: wrap;\n}\n.pkw-help {\n  position: relative;\n  display: inline-flex;\n  align-items: center;\n}\n.pkw-help-btn {\n  width: 16px;\n  height: 16px;\n  border-radius: 50%;\n  border: 1px solid var(--pkw-border-strong);\n  background: var(--pkw-surface);\n  color: var(--pkw-text-3);\n  font-size: 11px;\n  font-weight: 700;\n  line-height: 1;\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  cursor: help;\n  padding: 0;\n  font-family: var(--pkw-font);\n}\n.pkw-help-btn:hover,\n.pkw-help-btn:focus-visible {\n  background: var(--pkw-accent);\n  border-color: var(--pkw-accent);\n  color: var(--pkw-on-accent);\n  outline: none;\n}\n.pkw-help-tip {\n  position: fixed;\n  left: 0;\n  top: 0;\n  width: max-content;\n  max-width: 340px;\n  background: var(--pkw-surface);\n  color: var(--pkw-text-2);\n  border: 1px solid var(--pkw-border);\n  border-radius: var(--pkw-radius-s);\n  box-shadow: var(--pkw-shadow-lg);\n  padding: 10px 12px;\n  font-size: 12px;\n  font-weight: 400;\n  line-height: 1.6;\n  white-space: pre-wrap;\n  word-break: break-word;\n  text-align: left;\n  z-index: 9999;\n  pointer-events: none;\n}\n.pkw-help-tip::after {\n  content: "";\n  position: absolute;\n  left: 50%;\n  top: 100%;\n  transform: translateX(-50%);\n  border: 6px solid transparent;\n  border-top-color: var(--pkw-border);\n}\n\n/* fixed \u5B9A\u4F4D\u7684\u6C14\u6CE1\uFF1A\u7531 JS \u8BA1\u7B97\u4F4D\u7F6E\uFF0C\u7BAD\u5934\u4E0D\u53C2\u4E0E\uFF08\u907F\u514D\u52A8\u6001\u5B9A\u4F4D\u65F6\u9519\u4F4D\uFF09 */\n.pkw-help-tip--fixed::after {\n  display: none;\n}\n';

// src/client/index.tsx
var import_jsx_runtime13 = require("react/jsx-runtime");
var inject = ["slots", "sidebarRightTabs"];
var QUICK_ID = "pkw-quick";
var QUICK_KIND = "pkw-quick";
function apply(ctx) {
  try {
    window.__PKW_CLIENT_APPLIED__ = (window.__PKW_CLIENT_APPLIED__ || 0) + 1;
    if (window.console && console.log) console.log("[pkw] client apply, slots =", typeof ctx.slots);
  } catch {
  }
  injectStyle(styles_default);
  let disposeTab;
  disposeTab = ctx.slots.inject(
    "conversation.view",
    () => ctx.slots.register(
      {
        name: "conversation.view",
        id: "pkw-workspace",
        order: 50,
        label: () => "Obsidian\u5FEB\u8BFB"
      },
      (props) => /* @__PURE__ */ (0, import_jsx_runtime13.jsx)(WorkspaceShell, { ...props })
    )
  );
  ctx.effect(
    () => () => {
      disposeTab?.();
    },
    "pkw: workspace tab"
  );
  const hasRightSidebar = ctx.sidebarRightTabs && typeof ctx.sidebarRightTabs.register === "function";
  if (hasRightSidebar) {
    ctx.effect(
      () => ctx.sidebarRightTabs.register({
        id: QUICK_ID,
        kind: QUICK_KIND,
        priority: "extension",
        title: () => "Obsidian\u5FEB\u8BFB",
        guide: [
          {
            id: QUICK_ID,
            order: 10,
            title: () => "Obsidian\u5FEB\u8BFB",
            description: () => "\u65F6\u95F4 / \u540E\u7AEF\u72B6\u6001 / \u5FEB\u6377\u64CD\u4F5C",
            icon: QuickIcon
          }
        ]
      }),
      "pkw: right tab type"
    );
    ctx.effect(
      () => ctx.slots.inject(
        "sidebar.right.pane.tab",
        () => ctx.slots.register(
          {
            name: "sidebar.right.pane.tab",
            key: QUICK_ID,
            inject: (sessionId) => ({ sessionId })
          },
          (props) => /* @__PURE__ */ (0, import_jsx_runtime13.jsx)(QuickPanel, { ...props })
        )
      ),
      "pkw: right pane body"
    );
  } else if (window.console && console.log) {
    console.log("[pkw] sidebarRightTabs unavailable (needs GUI restart for package.json change)");
  }
  let disposeHeader;
  disposeHeader = ctx.slots.inject(
    "conversation.session.header.actions",
    () => ctx.slots.register(
      {
        name: "conversation.session.header.actions",
        id: "pkw-open-workspace",
        order: 90,
        inject: () => ({
          openQuick: () => {
            if (ctx.sidebarRight && typeof ctx.sidebarRight.openTab === "function") ctx.sidebarRight.openTab(QUICK_KIND);
          }
        })
      },
      (props) => /* @__PURE__ */ (0, import_jsx_runtime13.jsx)(HeaderButton, { ...props })
    )
  );
  ctx.effect(
    () => () => {
      disposeHeader?.();
    },
    "pkw: header button"
  );
  const PANEL_ID = "pkw-workspace-panel";
  let layoutService = null;
  if (typeof ctx.inject === "function") {
    ctx.inject(["layout"], (scoped) => {
      layoutService = scoped.layout;
    });
  }
  ctx.effect(() => {
    const offPanel = ctx.slots.register(
      {
        name: "main",
        key: PANEL_ID,
        inject: () => ({})
      },
      () => /* @__PURE__ */ (0, import_jsx_runtime13.jsx)("div", { className: "pkw-mainhost", children: /* @__PURE__ */ (0, import_jsx_runtime13.jsx)(WorkspaceShell, {}) })
    );
    const offRow = ctx.slots.register(
      {
        name: "sidebar.panellist",
        id: PANEL_ID,
        order: 1,
        label: () => "Obsidian\u5FEB\u8BFB"
      },
      (owner) => /* @__PURE__ */ (0, import_jsx_runtime13.jsx)(QuickIcon, { size: owner?.size ?? 16 })
    );
    return () => {
      try {
        if (layoutService?.panelInfo?.getSnapshot?.()?.activePanelId === PANEL_ID) layoutService.selectPanel?.(null);
      } catch {
      }
      if (typeof offRow === "function") offRow();
      if (typeof offPanel === "function") offPanel();
    };
  }, "pkw: sidebar entry");
}
return module.exports; } });
