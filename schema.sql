-- ============================================================
-- SHOESMART DATABASE SCHEMA
-- Run this first in MySQL Workbench / phpMyAdmin / CLI:
--   mysql -u root -p < schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS shoesmart;
USE shoesmart;

-- ── USERS TABLE (Login / Signup / Authentication) ───────────
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(15),
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('user','admin') DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ── PRODUCTS TABLE (Create Page / Admin Add Product) ────────
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    brand VARCHAR(60) NOT NULL,
    category ENUM('men','women','kids') NOT NULL,
    subcategory VARCHAR(60) NOT NULL,         -- e.g. running, sneakers, sandals
    price DECIMAL(10,2) NOT NULL,
    old_price DECIMAL(10,2) DEFAULT NULL,
    description TEXT,
    image_url VARCHAR(500) NOT NULL,
    sizes_available VARCHAR(120) NOT NULL,    -- comma separated e.g. "UK6,UK7,UK8"
    stock_qty INT DEFAULT 0,
    rating DECIMAL(2,1) DEFAULT 4.5,
    review_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ── WISHLIST TABLE (Unlimited Holds = Wishlist) ──────────────
-- Unlimited items per user, no expiry, no cap enforced (business rule)
CREATE TABLE IF NOT EXISTS wishlist (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE KEY unique_wish (user_id, product_id)  -- prevents duplicate adds
);

-- ── ORDERS TABLE (Payment Section) ───────────────────────────
CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    order_number VARCHAR(20) NOT NULL UNIQUE,   -- e.g. SM20260618001
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL,
    phone VARCHAR(15) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(60) NOT NULL,
    pincode VARCHAR(10) NOT NULL,
    state VARCHAR(60) NOT NULL,
    payment_method ENUM('COD','UPI','CARD','NETBANKING') NOT NULL,
    payment_status ENUM('pending','paid','failed') DEFAULT 'pending',
    subtotal DECIMAL(10,2) NOT NULL,
    delivery_fee DECIMAL(10,2) DEFAULT 0,
    total DECIMAL(10,2) NOT NULL,
    order_status ENUM('placed','processing','shipped','delivered','cancelled') DEFAULT 'placed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- ── ORDER ITEMS TABLE (line items per order, for invoice) ────
CREATE TABLE IF NOT EXISTS order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(150) NOT NULL,   -- snapshot at time of order
    size VARCHAR(10) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    quantity INT DEFAULT 1,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- ── SAMPLE PRODUCTS (so the site isn't empty on first run) ──
INSERT INTO products (name, brand, category, subcategory, price, old_price, description, image_url, sizes_available, stock_qty, rating, review_count) VALUES
('Nike Air Max 270', 'Nike', 'men', 'running', 12999, 18000, 'Max Air cushioning for all-day comfort.', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600&q=80', 'UK6,UK7,UK8,UK9,UK11', 24, 4.6, 2341),
('Adidas Ultraboost 22', 'Adidas', 'men', 'casual', 15999, 22000, 'Responsive BOOST midsole with Primeknit upper.', 'https://images.unsplash.com/photo-1608231387042-66d1773d3028?w=600&q=80', 'UK6,UK7,UK9,UK10', 18, 4.7, 1876),
('Nike Air Max 95 Women', 'Nike', 'women', 'sneakers', 11999, 16000, 'Bold visible Max Air cushioning, women-specific fit.', 'https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=600&q=80', 'UK3,UK4,UK5,UK6', 15, 4.5, 1543),
('Nike Revolution 6 Kids', 'Nike', 'kids', 'sports', 4999, 6500, 'Lightweight kids runner with cushioned foam sole.', 'https://images.unsplash.com/photo-1514989940723-e8e51635b782?w=600&q=80', 'UK9,UK10,UK12,UK13', 30, 4.6, 654);