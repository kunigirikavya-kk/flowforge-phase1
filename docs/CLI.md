# FlowForge CLI

Run from the backend directory:

```powershell
.\.venv\Scripts\python.exe -m app.cli --help
.\.venv\Scripts\python.exe -m app.cli workflow validate ..\demo\workflows\employee_onboarding.json
.\.venv\Scripts\python.exe -m app.cli workflow run ..\demo\workflows\employee_onboarding.json
.\.venv\Scripts\python.exe -m app.cli document process ..\demo\data\employees.csv
.\.venv\Scripts\python.exe -m app.cli etl run ..\demo\data\employees.csv ..\runtime\employees.xlsx
.\.venv\Scripts\python.exe -m scripts.concurrency_benchmark
```
