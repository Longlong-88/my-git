"""Apple 风格 Swagger UI 主题 — 作为自定义 CSS 提供给 /docs。"""

SWAGGER_CSS = """
/* ── Apple-Design Swagger UI Theme ──────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');

* {
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "SF Pro Text",
                 "Segoe UI", Roboto, sans-serif !important;
    -webkit-font-smoothing: antialiased;
}

/* Top bar */
.swagger-ui .topbar {
    background: #f5f5f7;
    border-bottom: 1px solid #e0e0e0;
    padding: 12px 0;
}

.swagger-ui .topbar .wrapper {
    max-width: 1400px;
    padding: 0 32px;
}

.swagger-ui .topbar a {
    font-size: 15px !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    color: #1d1d1f !important;
}

.swagger-ui .topbar img {
    display: none;
}

.swagger-ui .topbar .download-url-wrapper .select-label {
    color: #7a7a7a !important;
}

.swagger-ui .topbar .download-url-wrapper input[type="text"] {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    background: #ffffff !important;
    color: #1d1d1f !important;
    font-size: 13px !important;
    padding: 6px 12px !important;
}

/* Info section */
.swagger-ui .info {
    margin: 32px 0;
}

.swagger-ui .info .title {
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "SF Pro Display", sans-serif !important;
    font-size: 28px !important;
    font-weight: 600 !important;
    letter-spacing: -0.022em !important;
    color: #1d1d1f !important;
}

.swagger-ui .info .description p {
    font-size: 17px !important;
    line-height: 1.47 !important;
    color: #1d1d1f !important;
}

.swagger-ui .info a {
    color: #0066cc !important;
}

/* Tags / section headers */
.swagger-ui .opblock-tag {
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "SF Pro Display", sans-serif !important;
    font-size: 18px !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    color: #1d1d1f !important;
    border-bottom: 1px solid #e0e0e0;
    padding-bottom: 12px;
}

.swagger-ui .opblock-tag:hover {
    background: rgba(0, 0, 0, 0.02);
}

/* Operation blocks — white cards */
.swagger-ui .opblock {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    margin-bottom: 12px !important;
    box-shadow: none !important;
    background: #ffffff !important;
}

.swagger-ui .opblock .opblock-summary {
    border: none !important;
    padding: 12px 17px !important;
}

.swagger-ui .opblock .opblock-summary-description {
    font-size: 14px !important;
    color: #7a7a7a !important;
    letter-spacing: -0.01em !important;
}

/* HTTP method badges — pill style */
.swagger-ui .opblock .opblock-summary-method {
    border-radius: 9999px !important;
    padding: 4px 14px !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    letter-spacing: -0.01em !important;
    text-transform: uppercase !important;
    min-width: 60px;
    text-align: center;
}

/* GET */
.swagger-ui .opblock.opblock-get {
    border-color: #e0e0e0 !important;
    background: #ffffff !important;
}
.swagger-ui .opblock.opblock-get .opblock-summary-method {
    background: rgba(0, 102, 204, 0.08) !important;
    color: #0066cc !important;
}
.swagger-ui .opblock.opblock-get .opblock-summary {
    border-color: #e0e0e0 !important;
}

/* POST */
.swagger-ui .opblock.opblock-post {
    border-color: #e0e0e0 !important;
    background: #ffffff !important;
}
.swagger-ui .opblock.opblock-post .opblock-summary-method {
    background: rgba(52, 199, 89, 0.08) !important;
    color: #34c759 !important;
}
.swagger-ui .opblock.opblock-post .opblock-summary {
    border-color: #e0e0e0 !important;
}

/* PUT */
.swagger-ui .opblock.opblock-put {
    border-color: #e0e0e0 !important;
    background: #ffffff !important;
}
.swagger-ui .opblock.opblock-put .opblock-summary-method {
    background: rgba(255, 149, 0, 0.08) !important;
    color: #f59e0b !important;
}
.swagger-ui .opblock.opblock-put .opblock-summary {
    border-color: #e0e0e0 !important;
}

/* DELETE */
.swagger-ui .opblock.opblock-delete {
    border-color: #e0e0e0 !important;
    background: #ffffff !important;
}
.swagger-ui .opblock.opblock-delete .opblock-summary-method {
    background: rgba(255, 59, 48, 0.08) !important;
    color: #ff3b30 !important;
}
.swagger-ui .opblock.opblock-delete .opblock-summary {
    border-color: #e0e0e0 !important;
}

/* PATCH */
.swagger-ui .opblock.opblock-patch {
    border-color: #e0e0e0 !important;
    background: #ffffff !important;
}
.swagger-ui .opblock.opblock-patch .opblock-summary-method {
    background: rgba(94, 92, 230, 0.08) !important;
    color: #5e5ce6 !important;
}
.swagger-ui .opblock.opblock-patch .opblock-summary {
    border-color: #e0e0e0 !important;
}

/* Expanded operation body */
.swagger-ui .opblock-body {
    border-top: 1px solid #f0f0f0;
    padding: 17px 24px;
}

.swagger-ui .opblock-body pre {
    background: #f5f5f7 !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 8px !important;
    padding: 12px 17px !important;
    font-size: 13px !important;
}

/* Parameters table */
.swagger-ui .parameters-container {
    border: none !important;
}

.swagger-ui table thead tr td, .swagger-ui table thead tr th {
    background: #f5f5f7 !important;
    color: #7a7a7a !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em !important;
    text-transform: uppercase !important;
    border-bottom: 1px solid #e0e0e0 !important;
    padding: 8px 17px !important;
}

.swagger-ui table tbody tr td {
    font-size: 14px !important;
    color: #1d1d1f !important;
    border-bottom: 1px solid #f0f0f0 !important;
    padding: 8px 17px !important;
}

/* Response section */
.swagger-ui .responses-inner {
    padding: 17px !important;
}

.swagger-ui .responses-inner h4, .swagger-ui .responses-inner h5 {
    font-size: 15px !important;
    font-weight: 600 !important;
    color: #1d1d1f !important;
}

.swagger-ui .response-col_status {
    font-size: 14px !important;
    font-weight: 600 !important;
}

.swagger-ui .response-col_description {
    font-size: 14px !important;
    color: #1d1d1f !important;
}

.swagger-ui table tbody tr td.response-col_status {
    font-size: 14px !important;
    font-weight: 600 !important;
}

/* Model / Schema */
.swagger-ui .model-box {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
}

.swagger-ui .model {
    font-size: 14px !important;
    color: #1d1d1f !important;
}

.swagger-ui .model-toggle {
    font-size: 13px !important;
}

.swagger-ui section.models {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    background: #ffffff !important;
}

.swagger-ui section.models h4 {
    font-size: 18px !important;
    font-weight: 600 !important;
    color: #1d1d1f !important;
    letter-spacing: -0.02em !important;
}

/* Buttons */
.swagger-ui .btn {
    border-radius: 9999px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    letter-spacing: -0.01em !important;
    padding: 6px 18px !important;
    text-transform: none !important;
    border: 1px solid #e0e0e0 !important;
    background: #ffffff !important;
    color: #1d1d1f !important;
    box-shadow: none !important;
}

.swagger-ui .btn.execute {
    background: #0066cc !important;
    border-color: #0066cc !important;
    color: #ffffff !important;
}

.swagger-ui .btn.execute:hover {
    background: #0071e3 !important;
}

.swagger-ui .btn.authorize {
    background: #ffffff !important;
    border-color: #0066cc !important;
    color: #0066cc !important;
}

.swagger-ui .btn.authorize:hover {
    background: #0066cc !important;
    color: #ffffff !important;
}

.swagger-ui .btn.authorize svg {
    fill: #0066cc !important;
}

.swagger-ui .btn.authorize:hover svg {
    fill: #ffffff !important;
}

/* Try it out */
.swagger-ui .try-out__btn {
    border: 1px solid #0066cc !important;
    border-radius: 9999px !important;
    background: #ffffff !important;
    color: #0066cc !important;
    font-size: 13px !important;
    padding: 4px 16px !important;
}

.swagger-ui .try-out__btn:hover {
    background: #0066cc !important;
    color: #ffffff !important;
}

.swagger-ui .cancel-btn {
    border-radius: 9999px !important;
    font-size: 13px !important;
    padding: 4px 16px !important;
}

/* Text inputs */
.swagger-ui input[type="text"], .swagger-ui textarea {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    font-size: 14px !important;
    padding: 8px 12px !important;
    color: #1d1d1f !important;
}

.swagger-ui input[type="text"]:focus, .swagger-ui textarea:focus {
    border-color: #0066cc !important;
    box-shadow: 0 0 0 3px rgba(0, 102, 204, 0.1) !important;
    outline: none !important;
}

/* Select dropdown */
.swagger-ui select {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    font-size: 13px !important;
    padding: 6px 12px !important;
    color: #1d1d1f !important;
    background: #ffffff !important;
}

/* Response code badges */
.swagger-ui .response-col_status .response-undocumented {
    font-size: 12px !important;
    font-weight: 600 !important;
    color: #7a7a7a !important;
}

/* Auth modal */
.swagger-ui .dialog-ux .modal-ux {
    background: #ffffff !important;
    border-radius: 18px !important;
    border: 1px solid #e0e0e0 !important;
}

.swagger-ui .dialog-ux .modal-ux-header {
    border-bottom: 1px solid #e0e0e0 !important;
    padding: 17px 24px !important;
}

.swagger-ui .dialog-ux .modal-ux-header h3 {
    font-size: 18px !important;
    font-weight: 600 !important;
    color: #1d1d1f !important;
    letter-spacing: -0.02em !important;
}

.swagger-ui .dialog-ux .modal-ux-content {
    padding: 24px !important;
}

.swagger-ui .dialog-ux .modal-ux-content p {
    font-size: 14px !important;
    color: #1d1d1f !important;
}

.swagger-ui .auth-btn-wrapper {
    padding: 17px 24px !important;
    border-top: 1px solid #e0e0e0 !important;
}

.swagger-ui .auth-btn-wrapper .btn-done {
    background: #0066cc !important;
    border-color: #0066cc !important;
    color: #ffffff !important;
    border-radius: 9999px !important;
}

/* Servers dropdown */
.swagger-ui .servers > label select {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    font-size: 13px !important;
    padding: 6px 12px !important;
    background: #ffffff !important;
    color: #1d1d1f !important;
}

/* Scheme container */
.swagger-ui .scheme-container {
    background: #f5f5f7 !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    padding: 17px 24px !important;
    margin-bottom: 24px !important;
    box-shadow: none !important;
}

/* Loading spinner */
.swagger-ui .loading-container .loading::after {
    border-color: rgba(0, 102, 204, 0.12) !important;
    border-top-color: #0066cc !important;
}

/* Tab links */
.swagger-ui .tab li button.tablinks {
    font-size: 14px !important;
    font-weight: 500 !important;
    color: #7a7a7a !important;
}

.swagger-ui .tab li button.tablinks.active {
    color: #0066cc !important;
    border-bottom: 2px solid #0066cc !important;
}

/* Markdown content */
.swagger-ui .markdown p, .swagger-ui .markdown li {
    font-size: 14px !important;
    line-height: 1.47 !important;
    color: #1d1d1f !important;
}

.swagger-ui .markdown code {
    background: #f5f5f7 !important;
    border-radius: 5px !important;
    padding: 2px 6px !important;
    font-size: 13px !important;
    color: #0066cc !important;
}

/* Links */
.swagger-ui a {
    color: #0066cc !important;
}

/* Response headers table */
.swagger-ui .responses-table .response-col_description {
    color: #1d1d1f !important;
}

/* Highlighted code */
.swagger-ui .highlight-code {
    background: #f5f5f7 !important;
    border-radius: 8px !important;
}

/* Expand/collapse arrow */
.swagger-ui .arrow {
    fill: #7a7a7a !important;
}

.swagger-ui .opblock-control-arrow {
    fill: #7a7a7a !important;
}

/* Search / filter bar */
.swagger-ui .filter-container {
    padding: 0 !important;
    margin-bottom: 24px !important;
}

.swagger-ui .filter-container input {
    border: 1px solid #e0e0e0 !important;
    border-radius: 9999px !important;
    font-size: 14px !important;
    padding: 8px 17px !important;
    background: #ffffff !important;
    color: #1d1d1f !important;
}

.swagger-ui .filter-container input:focus {
    border-color: #0066cc !important;
    box-shadow: 0 0 0 3px rgba(0, 102, 204, 0.1) !important;
}
"""
