# Project structure

LeadTrack is one Django project (API and database) and one React project (the screens). Django serves the built React app at the site root.

```
./                            repository root
├── README.md                 how to run, set up and use the system
├── Dockerfile                builds and serves everything in one container
├── docs/PROJECT_STRUCTURE.md this file
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/               settings, root URLs, WSGI
│   └── core/
│       ├── models.py         data
│       ├── services.py       business rules
│       ├── serializers.py    API input and output
│       ├── views.py          API endpoints
│       ├── urls.py           API routes
│       ├── permissions.py    manager-only access
│       ├── pagination.py     page size for lists
│       ├── admin.py          Django /admin (recovery only)
│       ├── tests.py          automated checks of the rules
│       └── management/commands/
│           └── backup_db.py  database backup
└── frontend/
    ├── index.html
    ├── vite.config.js
    └── src/
        ├── main.jsx          React entry point
        ├── App.jsx           sign-in, header tabs by role
        ├── api.js            API calls, sign-in tokens, refresh
        ├── ui.jsx            shared labels, formatting, paged lists, totals
        ├── Crud.jsx          generic list with add, edit and delete
        ├── styles.css
        ├── pages/
        │   ├── Dashboard.jsx the figures for each role
        │   ├── Leads.jsx     lead list, filters and totals
        │   ├── Reports.jsx   manager: completed sales and commission
        │   ├── Users.jsx     manager: users
        │   ├── Products.jsx  manager: products and packages
        │   └── Settings.jsx  manager: lead sources
        └── leads/
            ├── NewLeadForm.jsx    create a lead
            ├── LeadFields.jsx     company, contact and lead detail fields
            ├── LeadDetail.jsx     one lead, with its panels
            ├── LeadEditForm.jsx   edit client details (owner, while active)
            ├── LeadFacts.jsx      read-only lead details
            ├── LeadCommission.jsx manager: each representative's commission share
            ├── LeadQuotation.jsx  quotation panel while awaiting payment
            ├── QuotationSheet.jsx printable quotation
            ├── LeadProducts.jsx   products sold
            ├── LeadUpdate.jsx     status change and comment
            └── LeadHistory.jsx    the lead's history
```

## Backend

- **models.py**: `User` (role: sales representative or manager), `ProductCategory` (managed in Settings), `Product`, `LeadStrategy` (lead source), `Lead` (company, contact, lead details, owner, status), `LeadCommission` (one sales representative's share of a lead's commission), `LeadItem` (product line), `Comment` (lead history: creation, status change, comment). History entries cannot be edited.
- **services.py**: the rules in one place. Visibility (managers see all leads; representatives see all active leads and their own closed ones), who may update (representatives, active leads only), duplicate detection, status moves (a comment is required), invoice email and its status, commission totals, dashboard figures and the sales report.
- **serializers.py**: commission fields are removed from responses for representatives. Commission is set only through the manager endpoint.
- **views.py**: leads (with filters, totals, status moves, products, comments, commission, invoice), users, products, lead sources, dashboard summary, sales report with CSV export.

## Frontend

- **App.jsx**: representatives get Dashboard and Leads. Managers also get Reports, Users, Products and Settings.
- **leads/**: each part of a lead is its own component. The create form and the edit form share the same field groups (`LeadFields.jsx`), so they stay consistent.
