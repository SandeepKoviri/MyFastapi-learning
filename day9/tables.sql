show TABLES;

create table categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE
) ENGINE = InnoDB;
desc categories;
Alter TABLE products Add COLUMN category_id INT NULL,
ADD CONSTRAINT fk_products_category
FOREIGN KEY(category_id) REFERENCES categories(id);
select * from products;

INSERT into categories(name) 
VALUES("Electronics"),
("Accessories"),("Home Office");
select * from categories;
select id,name from categories ORDER BY id;
select id,name,price,stock,category_id from products ORDER BY id;
