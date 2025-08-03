-- Sample database schema and data for testing
-- This file is automatically executed when PostgreSQL container starts

-- Create users table
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    age INTEGER CHECK (age >= 0),
    department VARCHAR(50),
    salary DECIMAL(10, 2),
    hire_date DATE,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create departments table
CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    manager_id INTEGER,
    budget DECIMAL(12, 2),
    location VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create projects table
CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    start_date DATE,
    end_date DATE,
    budget DECIMAL(12, 2),
    status VARCHAR(20) DEFAULT 'active',
    department_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create user_projects junction table
CREATE TABLE user_projects (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    project_id INTEGER NOT NULL,
    role VARCHAR(50),
    hours_allocated DECIMAL(5, 2),
    start_date DATE,
    end_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Add foreign key constraints
ALTER TABLE departments ADD CONSTRAINT fk_departments_manager 
    FOREIGN KEY (manager_id) REFERENCES users(id);

ALTER TABLE users ADD CONSTRAINT fk_users_department 
    FOREIGN KEY (department) REFERENCES departments(name);

ALTER TABLE projects ADD CONSTRAINT fk_projects_department 
    FOREIGN KEY (department_id) REFERENCES departments(id);

ALTER TABLE user_projects ADD CONSTRAINT fk_user_projects_user 
    FOREIGN KEY (user_id) REFERENCES users(id);

ALTER TABLE user_projects ADD CONSTRAINT fk_user_projects_project 
    FOREIGN KEY (project_id) REFERENCES projects(id);

-- Insert sample departments
INSERT INTO departments (name, budget, location) VALUES
    ('Engineering', 2500000.00, 'San Francisco'),
    ('Marketing', 800000.00, 'New York'),
    ('Sales', 1200000.00, 'Chicago'),
    ('HR', 400000.00, 'Austin'),
    ('Finance', 600000.00, 'Boston');

-- Insert sample users
INSERT INTO users (name, email, age, department, salary, hire_date, is_active) VALUES
    ('Alice Johnson', 'alice.johnson@company.com', 28, 'Engineering', 95000.00, '2022-01-15', true),
    ('Bob Smith', 'bob.smith@company.com', 35, 'Engineering', 110000.00, '2020-03-22', true),
    ('Carol Davis', 'carol.davis@company.com', 31, 'Marketing', 75000.00, '2021-06-10', true),
    ('David Wilson', 'david.wilson@company.com', 29, 'Sales', 68000.00, '2022-02-01', true),
    ('Eve Brown', 'eve.brown@company.com', 42, 'Engineering', 125000.00, '2019-08-15', true),
    ('Frank Miller', 'frank.miller@company.com', 38, 'Marketing', 82000.00, '2020-11-30', true),
    ('Grace Lee', 'grace.lee@company.com', 26, 'HR', 55000.00, '2023-01-10', true),
    ('Henry Taylor', 'henry.taylor@company.com', 33, 'Finance', 90000.00, '2021-04-20', true),
    ('Ivy Chen', 'ivy.chen@company.com', 27, 'Engineering', 88000.00, '2022-09-05', true),
    ('Jack Anderson', 'jack.anderson@company.com', 45, 'Sales', 95000.00, '2018-12-01', false);

-- Update manager references
UPDATE departments SET manager_id = 2 WHERE name = 'Engineering';
UPDATE departments SET manager_id = 3 WHERE name = 'Marketing';
UPDATE departments SET manager_id = 4 WHERE name = 'Sales';
UPDATE departments SET manager_id = 7 WHERE name = 'HR';
UPDATE departments SET manager_id = 8 WHERE name = 'Finance';

-- Insert sample projects
INSERT INTO projects (name, description, start_date, end_date, budget, status, department_id) VALUES
    ('Website Redesign', 'Complete overhaul of company website', '2024-01-01', '2024-06-30', 150000.00, 'active', 1),
    ('Mobile App Development', 'Native mobile app for iOS and Android', '2024-02-15', '2024-12-31', 300000.00, 'active', 1),
    ('Brand Refresh Campaign', 'New brand identity and marketing materials', '2024-03-01', '2024-08-31', 120000.00, 'active', 2),
    ('Sales Automation Tool', 'CRM integration and automation workflows', '2024-01-15', '2024-09-30', 200000.00, 'active', 3),
    ('Employee Onboarding System', 'Digital onboarding platform', '2024-04-01', '2024-11-30', 80000.00, 'planning', 4),
    ('Financial Reporting Dashboard', 'Real-time financial analytics dashboard', '2024-05-01', '2024-10-31', 100000.00, 'planning', 5),
    ('Legacy System Migration', 'Migrate old systems to cloud infrastructure', '2023-06-01', '2024-03-31', 450000.00, 'completed', 1);

-- Insert user-project assignments
INSERT INTO user_projects (user_id, project_id, role, hours_allocated, start_date, end_date) VALUES
    (1, 1, 'Frontend Developer', 40.00, '2024-01-01', '2024-06-30'),
    (2, 1, 'Tech Lead', 30.00, '2024-01-01', '2024-06-30'),
    (5, 1, 'Senior Developer', 35.00, '2024-01-01', '2024-06-30'),
    (1, 2, 'Frontend Developer', 40.00, '2024-02-15', '2024-12-31'),
    (2, 2, 'Project Manager', 25.00, '2024-02-15', '2024-12-31'),
    (9, 2, 'Backend Developer', 40.00, '2024-02-15', '2024-12-31'),
    (3, 3, 'Marketing Lead', 40.00, '2024-03-01', '2024-08-31'),
    (6, 3, 'Creative Director', 30.00, '2024-03-01', '2024-08-31'),
    (4, 4, 'Sales Lead', 35.00, '2024-01-15', '2024-09-30'),
    (10, 4, 'Sales Manager', 25.00, '2024-01-15', '2024-09-30'),
    (7, 5, 'HR Lead', 40.00, '2024-04-01', '2024-11-30'),
    (8, 6, 'Finance Lead', 35.00, '2024-05-01', '2024-10-31'),
    (2, 7, 'Tech Lead', 40.00, '2023-06-01', '2024-03-31'),
    (5, 7, 'Senior Developer', 40.00, '2023-06-01', '2024-03-31');

-- Create indexes for better query performance
CREATE INDEX idx_users_department ON users(department);
CREATE INDEX idx_users_active ON users(is_active);
CREATE INDEX idx_users_hire_date ON users(hire_date);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_projects_department ON projects(department_id);
CREATE INDEX idx_user_projects_user ON user_projects(user_id);
CREATE INDEX idx_user_projects_project ON user_projects(project_id);