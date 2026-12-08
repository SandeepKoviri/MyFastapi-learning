create database if not exists ecommerce_shop character set utf8mb4;
use ecommerce_shop;
create table if not EXISTS products(
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    stock INT UNSIGNED NOT NULL,
    CONSTRAINT chk_product_price_positive CHECK (price >0)
);
desc products;