# ShopEase — Full-Stack E-Commerce App

ShopEase is a full-stack e-commerce web application built with **React (Vite + Redux Toolkit)** on the frontend and **FastAPI + MySQL** on the backend. It features user registration with **SMTP email OTP verification**, **HMAC-SHA256 Bearer token authentication**, a **filterable product catalog**, **protected product management (CRUD)**, and a **Redux-powered wishlist**.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Database Setup](#database-setup)
- [Environment Configuration](#environment-configuration)
- [Running the Application](#running-the-application)
- [API Reference](#api-reference)
- [Frontend Routes](#frontend-routes)
- [Security Highlights](#security-highlights)
- [Available Scripts](#available-scripts)

---

## Features

### Authentication & Email Verification
- **User Registration** (`POST /auth/register`) with input validation and password hashing via `pwdlib`.
- **Email OTP Verification** (`POST /auth/send-otp`, `POST /auth/verify-otp`):
  - Generates a 6-digit OTP using `secrets.randbelow`.
  - Stores only an HMAC-SHA256 hash of the OTP in MySQL (never plaintext).
  - Enforces a 5-minute OTP lifetime, 60-second resend cooldown, and maximum 5 verification attempts.
  - Sends verification codes via SMTP with STARTTLS.
- **Token-Based Login** (`POST /auth/login`):
  - Verifies credentials and ensures the user's email is verified before issuing a 24-hour signed Bearer token (`access_token`).
  - Frontend persists session state in `localStorage` and automatically attaches `Authorization: Bearer <token>` on API requests via an Axios interceptor.

### Product Catalog & Management
- **Browse & Filter Products**:
  - Live search by product name.
  - Filter by **Category** (`Electronics`, `Fashion`, `Footwear`, `Accessories`) and **Budget** (`Low`, `Medium`, `High`).
  - Sort by **Rating** (High to Low / Low to High).
- **Product Details**: View full product specifications, pricing, stock, delivery time, warranty, highlights, and key features.
- **Protected CRUD Operations**:
  - Logged-in, verified users can **Add**, **Edit**, and **Delete** products.
  - Unauthenticated write requests (`POST`, `PUT`, `DELETE`) are rejected with `401 Unauthorized`.
- **Auto-Seeding**: On first request, the backend creates the `products` table if missing and seeds it with sample items from `db.json` if the table is empty.

### Wishlist
- Managed with **Redux Toolkit** (`wishlistSlice`), allowing users to add/remove items and track the wishlist count directly in the navbar.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite 8, React Router DOM 7, Redux Toolkit, React Redux, Axios |
| **Backend** | Python 3.13, FastAPI, Uvicorn, Pydantic, `pwdlib`, `python-dotenv` |
| **Database** | MySQL (`mysql-connector-python`) |
| **Linting & Build** | ESLint 10, Vite |

---

## Project Structure

```text
E-Commerce-React-App/
├── backend/
│   ├── .env                        # Backend environment variables (not committed)
│   └── app/
│       ├── database.py             # MySQL connection & FastAPI dependency
│       ├── main.py                 # FastAPI app, CORS, exception handlers, health routes
│       └── routers/
│           ├── auth.py             # Register, OTP send/verify, login, Bearer token auth
│           └── products.py         # Public read & authenticated CRUD for products
├── public/                         # Static public assets
├── src/
│   ├── app/
│   │   └── store.js                # Redux store configuration
│   ├── components/
│   │   ├── Navbar.jsx              # Navigation bar with auth state & wishlist counter
│   │   └── ProductCard.jsx         # Product card with view/edit/delete/wishlist actions
│   ├── features/
│   │   └── wishlistSlice.js        # Redux slice for wishlist state
│   ├── pages/
│   │   ├── Home.jsx                # Landing page (hero, categories, featured items, promo)
│   │   ├── Products.jsx            # Product listing with search, filters, and sorting
│   │   ├── ProductDetails.jsx      # Detailed product view
│   │   ├── AddProduct.jsx          # Protected form to create a product
│   │   ├── EditProduct.jsx         # Protected form to update a product
│   │   ├── Register.jsx            # User registration form
│   │   ├── VerifyEmail.jsx         # OTP request & email verification page
│   │   ├── Login.jsx               # Login form
│   │   ├── Logout.jsx              # Clears session and redirects to login
│   │   └── Wishlist.jsx            # Wishlist management page
│   ├── routes/
│   │   ├── AppRoutes.jsx           # Application route definitions
│   │   └── ProtectedRoute.jsx      # Auth guard for protected routes
│   ├── services/
│   │   └── api.js                  # Axios instance (baseURL + Bearer token interceptor)
│   ├── App.jsx                     # Root component managing user session state
│   ├── index.css                   # Global and component styles
│   └── main.jsx                    # React entry point
├── db.json                         # Sample seed data for products
├── Project.sql                     # MySQL database and table schema
├── package.json                    # Frontend dependencies and scripts
└── vite.config.js                  # Vite configuration
```

---

## Prerequisites

- **Node.js** (v18+ recommended) and **npm**
- **Python** 3.11+ (tested on 3.13)
- **MySQL Server** running locally or remotely
- **SMTP Credentials** (e.g., Gmail App Password) for sending OTP verification emails

---

## Database Setup

Run [Project.sql](./Project.sql) in your MySQL client to create the `shopease` database and the `users` and `products` tables:

```sql
SOURCE Project.sql;
```

Or via command line:

```bash
mysql -u root -p < Project.sql
```

> **Note:** If the `products` table is empty when the API starts receiving product requests, FastAPI automatically populates it with the sample products from `db.json`.

---

## Environment Configuration

Create a `backend/.env` file with your MySQL, SMTP, and secret settings:

```env
# MySQL Database
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=shopease

# SMTP Email Settings (for OTP verification)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_APP_PASSWORD=your_app_password

# Security Secrets
OTP_SECRET=replace_with_a_long_random_secret
# Optional separate secret for signing Bearer tokens (falls back to OTP_SECRET if omitted)
AUTH_SECRET=replace_with_another_long_random_secret
```

---

## Running the Application

### 1. Start the FastAPI Backend

Install Python dependencies (from the parent workspace `requirement.txt` or your virtual environment) and run Uvicorn on port `8005`:

```bash
cd backend/app
uvicorn main:app --reload --port 8005
```

Or from `backend/`:

```bash
uvicorn app.main:app --reload --port 8005
```

- API base URL: `http://127.0.0.1:8005`
- Interactive Swagger docs: `http://127.0.0.1:8005/docs`

### 2. Start the React Frontend

In a separate terminal from the project root (`E-Commerce-React-App/`):

```bash
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`

---

## API Reference

### Health & Diagnostics

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health/db` | Public | Returns connected MySQL database name and status |
| `GET` | `/test-db` | Public | Executes `SELECT 1` to verify MySQL connectivity |

### Authentication (`/auth`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | Public | Registers a new user (`name`, `email`, `password`) |
| `POST` | `/auth/send-otp` | Public | Sends a 6-digit verification code to an unverified user's email |
| `POST` | `/auth/verify-otp` | Public | Verifies the 6-digit OTP and marks the user as verified |
| `POST` | `/auth/login` | Public | Authenticates a verified user and returns user info + `access_token` |

### Products (`/products`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/products` | Public | Lists all products ordered by newest first |
| `GET` | `/products/{id}` | Public | Retrieves details for a single product |
| `POST` | `/products` | Bearer Token | Creates a new product |
| `PUT` | `/products/{id}` | Bearer Token | Updates an existing product |
| `DELETE` | `/products/{id}` | Bearer Token | Deletes a product |

---

## Frontend Routes

| Path | Access | Component |
| --- | --- | --- |
| `/` | Public | `Home` |
| `/products` | Public | `Products` |
| `/products/:id` | Public | `ProductDetails` |
| `/wishlist` | Public | `Wishlist` |
| `/register` | Public | `Register` |
| `/verify-email` | Public | `VerifyEmail` |
| `/login` | Public | `Login` |
| `/logout` | Public | `Logout` |
| `/add-product` | Protected | `AddProduct` |
| `/edit-product/:id` | Protected | `EditProduct` |

---

## Security Highlights

- **Password Hashing**: Passwords are hashed using `pwdlib` (`PasswordHash.recommended()`), never stored in plaintext.
- **OTP Protection**: OTP codes are HMAC-SHA256 hashed with `OTP_SECRET`, expire after 5 minutes, enforce a 60-second resend delay, and lock after 5 failed attempts.
- **Token Verification**: Mutating product routes (`POST`, `PUT`, `DELETE`) verify the `Authorization: Bearer <token>` signature using constant-time `hmac.compare_digest`, check token expiration, and confirm the user is verified in MySQL.
- **Input & URL Validation**: Pydantic schemas validate field lengths, numeric bounds (`price >= 0`, `stock >= 0`, `0 <= rating <= 5`), and restrict product image URLs to `http://` or `https://` schemes.
- **SQL Injection Prevention**: All database queries use parameterized placeholders (`%s`).
- **CORS Restrictions**: Allowed origins are restricted to `http://localhost:5173` and `http://127.0.0.1:5173`.
- **No Validation Echoing**: Custom `RequestValidationError` handling on `/auth/register` avoids echoing submitted request values in `422` responses.

---

## Available Scripts

Run from `E-Commerce-React-App/`:

| Command | Description |
| --- | --- |
| `npm run dev` | Starts the Vite development server |
| `npm run build` | Builds the production bundle to `dist/` |
| `npm run lint` | Runs ESLint across the frontend codebase |
| `npm run preview` | Previews the production build locally |
