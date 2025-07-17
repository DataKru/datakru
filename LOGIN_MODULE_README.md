# Login Module for Data Engineering Portal

## Overview

This login module provides complete user authentication and authorization for the Data Engineering Portal using MySQL database backend and JWT token-based authentication.

## Features

- ✅ User Registration with email validation
- ✅ Secure Login with password hashing (bcrypt)
- ✅ JWT Token-based authentication
- ✅ Protected routes and dashboard
- ✅ MySQL database integration
- ✅ Modern responsive UI with Bootstrap
- ✅ Form validation and error handling
- ✅ User profile management

## Prerequisites

1. **MySQL Database**: Make sure MySQL is installed and running
2. **Python Dependencies**: Install the new requirements

## Setup Instructions

### 1. Install Dependencies

```bash
cd dataengineeringapp
pip install -r requirements.txt
```

### 2. Database Configuration

Create a `.env` file in the root directory with your database configuration:

```env
# Database Configuration
DATABASE_URL=mysql+pymysql://root:your_password@localhost:3306/dataengineering_db

# Authentication Configuration
SECRET_KEY=your-super-secret-key-change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 3. Initialize Database

Run the database initialization script:

```bash
# Create database and tables
python init_db.py --create-db

# Or if database already exists
python init_db.py
```

This will:
- Create the `dataengineering_db` database
- Create the `users` table
- Add default admin user (username: `admin`, password: `secret`)
- Add test user (username: `testuser`, password: `secret`)

### 4. Start the Application

```bash
python main.py
```

The application will be available at: http://localhost:8000

## Available Endpoints

### Web Interface
- **Home**: http://localhost:8000/
- **Login**: http://localhost:8000/auth/login
- **Register**: http://localhost:8000/auth/register
- **Dashboard**: http://localhost:8000/auth/dashboard (protected)

### API Endpoints
- **Login API**: `POST /api/auth/token`
- **Register API**: `POST /api/auth/api/register`
- **User Profile**: `GET /api/auth/me` (protected)
- **Logout**: `POST /api/auth/logout`

## Default Users

### Admin User
- **Username**: `admin`
- **Password**: `secret`
- **Email**: `admin@dataengineering.com`
- **Role**: Administrator

### Test User
- **Username**: `testuser`
- **Password**: `secret`
- **Email**: `test@dataengineering.com`
- **Role**: Regular User

## Database Schema

### Users Table
```sql
CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME ON UPDATE CURRENT_TIMESTAMP
);
```

## Security Features

1. **Password Hashing**: Uses bcrypt for secure password storage
2. **JWT Tokens**: Stateless authentication with configurable expiration
3. **Input Validation**: Pydantic schemas for data validation
4. **SQL Injection Protection**: SQLAlchemy ORM prevents SQL injection
5. **CORS Configuration**: Configurable cross-origin resource sharing

## API Usage Examples

### Register a New User
```bash
curl -X POST "http://localhost:8000/api/auth/api/register" \
     -H "Content-Type: application/json" \
     -d '{
       "username": "newuser",
       "email": "newuser@example.com",
       "password": "securepassword",
       "full_name": "New User"
     }'
```

### Login and Get Token
```bash
curl -X POST "http://localhost:8000/api/auth/token" \
     -H "Content-Type: application/x-www-form-urlencoded" \
     -d "username=admin&password=secret"
```

### Access Protected Endpoint
```bash
curl -X GET "http://localhost:8000/api/auth/me" \
     -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

## File Structure

```
dataengineeringapp/
├── app/
│   ├── database.py              # Database configuration
│   ├── models/
│   │   └── user.py             # User database model
│   ├── schemas/
│   │   └── user.py             # Pydantic schemas
│   ├── services/
│   │   └── auth.py             # Authentication logic
│   └── routers/
│       └── auth.py             # Authentication routes
├── templates/
│   └── auth/
│       ├── login.html          # Login page
│       ├── register.html       # Registration page
│       └── dashboard.html      # User dashboard
├── init_db.py                  # Database initialization
├── requirements.txt            # Dependencies
└── LOGIN_MODULE_README.md      # This file
```

## Troubleshooting

### Database Connection Issues
1. Ensure MySQL is running: `sudo systemctl start mysql`
2. Check database credentials in `.env` file
3. Create database manually: `CREATE DATABASE dataengineering_db;`

### Authentication Issues
1. Check if JWT secret key is set in `.env`
2. Verify token expiration time
3. Ensure proper token format in Authorization header

### Permission Issues
1. Check user `is_active` status in database
2. Verify route protection decorators
3. Check user roles for admin-only features

## Next Steps

1. **Session Management**: Implement proper session handling for web interface
2. **Password Reset**: Add password reset functionality
3. **Email Verification**: Add email verification for new registrations
4. **Role-Based Access**: Implement more granular role-based permissions
5. **Audit Logging**: Add user activity logging
6. **Rate Limiting**: Implement login attempt rate limiting

## Support

For issues or questions about the login module, please check:
1. Database connection and credentials
2. Required dependencies are installed
3. MySQL service is running
4. Check application logs for detailed error messages 