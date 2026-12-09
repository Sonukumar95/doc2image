# Troubleshooting
- Word service starting: wait for bounded readiness checks; PDFs still work after reset.
- 401: verify runtime token against backend secret.
- 503: retry later; service may be busy or starting.
- 504: try a smaller Word document or export from Word to PDF.
- Canvas failure: choose a lower DPI or fewer pages; 600 DPI is not guaranteed on all devices.
- ZIP too large: select smaller batches or download pages individually.
- Missing Word fonts: export from original Word installation to PDF for maximum fidelity.
- CORS/CSP: configure exact HTTPS origins in Render and frontend _headers.
