# LeadTrack: lead and commission management

A simple web system (React front end, Django API, SQLite database) between the **manager** and the **sales representatives**. Representatives create and work leads; the manager splits each lead's commission between the sales representatives who worked on it.

| | Sales representative | Manager |
|---|---|---|
| Create leads | Yes | No |
| See leads | All active leads from every representative, plus closed leads they worked on | All leads, filtered by representative, status, date and search |
| Work leads (status, comments) | Active leads | View only |
| Products sold | Add to active leads; change or remove only the lines they added | View only |
| Edit client details | Own active leads | No |
| Commission | Not shown | Split by hand between representatives for each lead; totals on the Leads page and Dashboard |
| Products | Choose from active ones | Add, update, delete |
| Lead sources | Add with the **+** button | Add, update, delete |
| Users | | Add with login, reset password, deactivate, delete |
| Sales report | | Completed leads with commission, date range, CSV and print |

## Run it
You need Python 3.10 or newer and Node.js 18 or newer.

**1. Build the web system (once, and after any front-end change)**
```bash
cd frontend
npm install
npm run build
```

**2. Start the server**
```bash
cd ../backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # this is the first manager (password of 10+ characters)
python manage.py test              # optional check
python manage.py runserver
```
Open **http://localhost:8000/** and sign in.

*Live development:* keep `runserver` running, and in `frontend` run `npm run dev`, then open http://localhost:5173/.

## Set up the data
Sign in as the manager and work through these tabs:
1. **Products:** each product or package with its category and list price. Managers add and maintain the categories in Settings.
2. **Settings:** the lead sources (for example Through Ads, Referral, LinkedIn).
3. **Users:** each sales representative with a username, name, email and password. Representatives sign in with those details.

## Leads
**Create (sales representative).** Company details, contact person, lead details (lead source, expected close date), products sold, starting status and an opening note. A new lead starts as Proposal Shared, with at least one product. Payment is recorded when the lead is won. The creator becomes the sales representative in charge.

**Statuses:** Proposal Shared, Won, Partially Won, Lost, Commission Assigned. A proposal can become Won, Partially Won or Lost. Choosing Won or Partially Won records the payment: amount, date paid, how it was paid (M-Pesa, cash, bank transfer, cheque, card or other) and an optional reference. Won needs the lead paid in full. Partially Won keeps the balance open, and recording the rest of the payment makes the lead Won. Won and Lost leads cannot go back to Proposal Shared. Commission Assigned is set automatically once a won lead's commission is split. Nothing is saved until **Comment changes and update lead** is pressed. That one save covers the product changes, the status, any money received and the comment, and is recorded as a single history entry. If any part is refused, nothing is saved. Every lead has at least one product.

**Products.** Any sales representative working an active lead can add a product line, and can change or remove only the lines they added. Product changes are staged on the lead and saved together with the update, when the representative presses **Comment changes and update lead**.

**Quotation.** From Proposal Shared onward, the sales representative sees a quotation panel built from the lead's details and current products. Preview it, print or save it as a PDF, and send it to the contact from their own mail. Mark it as sent to put it In review; it returns to Not yet sent if the products change. Sending is recorded in the lead's history and kept across sessions.

**Visibility.** Active leads are visible to all representatives. A closed lead is visible to the representative in charge and to every representative who worked on it (commented, changed its status, or added a product).

**Duplicates.** A new lead is blocked if an active lead already has the same company name, company email or contact email. The message names that lead.

**History.** Each lead keeps its history: creation, status changes, comments and product changes (added, changed or removed), with who did it, when, and the status at the time. History is never edited, so a product that is later removed still shows who added it.

Only the sales representative in charge can edit the client details.

## M-Pesa payments
On an active lead, the sales representative presses **Pay with M-Pesa**. The phone number is filled in from the contact's phone and the amount from the balance owed; both can be changed before the prompt is sent. The customer then gets an M-Pesa prompt and enters their PIN. The payment is recorded on the lead as soon as Safaricom confirms it, with the M-Pesa receipt as its reference. A payment that is cancelled or fails records nothing.

Rules:
- Only whole shillings can be requested, and not more than the balance. Any cents are recorded with the manual payment fields.
- One prompt waits at a time for each lead.
- Once the prompt is sent, it goes to that phone, so a different number can only be used after the first prompt has finished.
- If Safaricom gives no answer, the request is marked **Needs checking**. Check the M-Pesa statement before asking the customer to pay again.
- Won needs the balance paid in full, whether the money came through M-Pesa or was entered by hand. Partially Won needs some money received.

Setup: fill in the values from the Safaricom Daraja portal (see `backend/.env.example`). Safaricom must reach `MPESA_CALLBACK_URL` over public HTTPS, for example `https://your-domain.com/api/mpesa/callback/`. The system also asks Safaricom for the result itself while the window is open or the lead is opened, so a payment is still recorded if the callback cannot arrive.

## Commission (manager only)
The manager splits each lead's commission between sales representatives by setting a **percentage for each one**, by hand. Every active sales representative is listed, and those who worked on the lead are marked. Shares can add up to 100%; any part left unassigned stays with the company. Each share is that percentage of the lead's value. The panel lists what each representative did on the lead (created it, comments, status changes, product changes), taken from its history, so work that was later changed or removed still counts. Saving shows a confirmation with the split. Representatives never see commission. When the manager splits the commission of a **Won** lead, the lead moves to **Commission Assigned**, so the manager can tell at a glance which won sales are still waiting for their commission.

The Leads page shows the commission per lead and totals: commission on completed leads and on open leads. The Dashboard shows commission by sales representative. The Reports page lists completed sales with their commission and can be downloaded as CSV or printed.

## Removing data
- **Inside the system (manager):** delete a lead, product, lead source or user. A product, lead source or user that history depends on cannot be deleted; untick **Active** instead.
- **Start completely fresh:** stop the server, delete `backend/db.sqlite3` (and `-wal` and `-shm` files if present), then run `python manage.py migrate` and `createsuperuser` again.
- **Keep the tables but empty them:** `python manage.py flush`, then `createsuperuser`.

Back up before removing data: `python manage.py backup_db --dir backups`.

## Deploy
1. Build the front end (`npm run build`), or use the `Dockerfile` in this folder.
2. Run Django with gunicorn behind nginx or Caddy with HTTPS.
3. Set `SECRET_KEY`, `DEBUG=0`, `ALLOWED_HOSTS=your-domain`, `CSRF_TRUSTED_ORIGINS=https://your-domain` and `SQLITE_PATH=/data/db.sqlite3` (a persistent disk).
4. Run `migrate`, `collectstatic` and `createsuperuser`.
5. Back up daily with `python manage.py backup_db --dir /backups --keep 30`.

## Common problems
- Blank page at http://localhost:8000/: run `npm run build` in `frontend`, then restart `runserver`.
- "No such table": run `python manage.py migrate`.
- Signed out after 8 hours: sign in again.
