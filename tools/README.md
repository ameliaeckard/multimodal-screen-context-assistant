# Controlled testing tools

Run from the cloned repository:

```powershell
py tools/demo_app.py
py tools/demo_app.py --native
```

The default is a local semantic HTML form. No server or remote resource is used.
The optional native Windows form uses built-in Windows PowerShell and WinForms
standard controls. If execution policy blocks the script, use the browser
fallback; do not bypass policy. Inspect the actual UI Automation patterns on
the presentation machine before claiming either form supports Iris execution.

Choose a reproducible error, manually observe the error state, and let Iris
inspect it using the ordinary application-agnostic workflow. The valid
synthetic directory is demo:/output; batch size is 1–100, the name must be
nonempty, and Enable configuration must be checked. Restore valid state,
then reproduce the same error for recurrence testing. The optional exported
log records only synthetic action names, timestamps and validation state,
not field values. It is independent of the model's claims.

Do not ask Iris to export logs, open real files, modify system settings, or
use sensitive controls. Controlled results must be reported separately
from generalization tests on external applications. The native and browser
forms are not special-cased in Iris.
