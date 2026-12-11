# LeadTrack – Lead & Commission Management System

## 1. Project Description

LeadTrack is a web-based lead tracking and commission management system designed to help organizations manage sales leads, monitor sales representatives' activities, record customer payments and allocate commissions.

The system provides a centralized platform where sales representatives can manage potential customers and track sales progress, while managers oversee leads, monitor performance and manage commission allocations.

## 2. Problem Statement

Many organizations rely on spreadsheets and manual processes to manage sales leads and commissions.

This creates challenges such as:
- Loss of sales records and important customer information.
- Difficulty tracking which representative handled a particular lead.
- Limited visibility into ongoing sales activities.
- Challenges monitoring payments and outstanding balances.
- Difficulty calculating and distributing commissions fairly.
- Lack of centralized sales reports and performance monitoring.

## 3. Proposed Solution

LeadTrack provides a centralized system that allows organizations to manage the entire sales process.

It enables sales representatives to record leads, update their progress, manage products and record customer payments. Managers can monitor all sales activities, allocate commissions and generate reports.

## 4. Technologies Used

| Component | Technology |
|---|---|
| Frontend | React.js |
| Backend | Python / Django |
| API | Django REST API |
| Database | SQLite |
| Payment Integration | Safaricom Daraja API (M-Pesa) |
| Development Server | Vite |

## 5. System Users

**Sales Representative**
- Create and manage leads.
- Update lead statuses.
- Add comments and products.
- Generate and manage quotations.
- Record customer payments.
- Track lead activity history.

**Manager**
- View and monitor all leads.
- Manage sales representatives.
- Manage products and lead sources.
- Allocate commissions.
- Monitor sales performance.
- Generate and export sales reports.

## 6. Main System Features

1. **User Authentication:** Secure login and role-based access for managers and sales representatives.
2. **Lead Management:** Create, update and track sales leads.
3. **Product Management:** Manage products and packages offered to customers.
4. **Quotation Management:** Generate, preview and print customer quotations.
5. **Payment Management:** Record manual payments and receive M-Pesa payments through STK Push.
6. **Lead History:** Track changes, comments and activities performed by representatives.
7. **Commission Management:** Allow managers to allocate commission percentages among representatives.
8. **Dashboard:** Display sales activities and performance statistics.
9. **Sales Reports:** Generate, print and export completed sales records.

## 7. Lead Management Workflow

1. A sales representative creates a new lead.
2. Products or packages are added to the lead.
3. A quotation is generated and shared with the potential customer.
4. The representative updates the lead as the sales process progresses.
5. Customer payments are recorded manually or through M-Pesa.
6. The lead is marked Won, Partially Won or Lost.
7. The manager allocates commission when a lead is Won.
8. Sales information is available through the dashboard and reports.

## 8. Project Setup

### Requirements
- Python 3.10 or newer
- Node.js 18 or newer
- npm

### Frontend Setup

```bash
cd frontend
npm install
npm run build
```

### Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Apply migrations and create a manager account:

```bash
python manage.py migrate
python manage.py createsuperuser
```

Start the application:

```bash
python manage.py runserver
```

Open the application in your browser:

http://localhost:8000/

## 9. Expected Outcomes

LeadTrack aims to:
- Improve sales lead management.
- Reduce reliance on manual spreadsheets.
- Improve accountability among sales representatives.
- Provide better visibility into sales activities.
- Simplify payment tracking.
- Improve commission allocation and reporting.
- Centralize sales information in one system.

## 10. Conclusion

LeadTrack provides an integrated solution for managing sales leads, customer payments and sales commissions. By centralizing sales activities, the system improves record keeping, accountability and management oversight while reducing the challenges associated with manual sales tracking.

---

**Project:** LeadTrack – Lead & Commission Management System  
**Frontend:** React.js  
**Backend:** Django  
**Database:** SQLite