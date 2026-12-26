# Estante — Library Management System

A Python web application for managing a library catalog, organizing books into categories, and tracking loans. The system provides role-based access for readers and administrators, server-side validation, and automated tests.

## Key Features

- **Catalog management:** Create, view, update, and delete books and categories.
- **Search and filtering:** Find books by title and filter the catalog by category.
- **Category integrity:** Prevent deletion of categories that still contain books.
- **Role-based access:** Separate read-only user permissions from administrator permissions.
- **Loan tracking:** Register loans with borrower details, calculate a seven-day expected return date, and record returned books.
- **Loan constraints:** Prevent a book with an outstanding loan from being loaned again or deleted.
- **Session-based authentication:** Maintain user sessions with configurable secure cookie settings.
- **Automated tests:** Run the test suite with pytest.

## Technology Stack

- **Backend:** Python 3.11+, FastAPI
- **Database / ORM:** SQLite, SQLAlchemy
- **Templating:** Jinja2
- **Application server:** Uvicorn
- **Testing:** pytest, HTTPX
- **Other:** HTML/CSS static assets, OpenPyXL

## Getting Started

### Requirements

- Python 3.11 or later
- Windows PowerShell (commands below can be adapted for other operating systems)

### 1. Create and activate a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Configure the session secret

Set a stable secret before starting the application so sessions remain valid across restarts:

```powershell
$env:SESSION_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For HTTPS deployments, enable secure cookies:

```powershell
$env:SESSION_HTTPS_ONLY = "true"
```

### 4. Run the application

```powershell
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. The SQLite database file (`biblioteca.db`) is created automatically in the project directory.

## Demo Accounts

The application initializes two fixed accounts:

| Username | Password | Permissions |
| --- | --- | --- |
| `usuario` | `usuario` | View books and categories |
| `administrador` | `administrador` | Manage books, categories, and loans |

These are predefined application accounts; the project does not include user registration or account management. Replace or redesign the default credentials and authentication setup before any production deployment.

## Running Tests

```powershell
python -m pytest
```

## Engineering Highlights

This project demonstrates server-side application development with FastAPI, relational data modeling with SQLAlchemy, session-based access control, business-rule validation, and automated testing.

## Author

**Pablo Nicolas Parets** — [GitHub Profile](https://github.com/PabloNicolasParets)
