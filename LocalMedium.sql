-- USERS
CREATE TABLE users (
    user_id INT PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100),
    registration_date DATE,
    region VARCHAR(50)
);

-- CATEGORIES
CREATE TABLE categories (
    category_id INT PRIMARY KEY,
    name VARCHAR(100),
    description TEXT
);

-- PRODUCTS
CREATE TABLE products (
    product_id INT PRIMARY KEY,
    name VARCHAR(100),
    price DECIMAL(10,2),
    brand VARCHAR(100),
    rating DECIMAL(3,2),
    category_id INT REFERENCES categories(category_id)
);

-- ORDERS
CREATE TABLE orders (
    order_id INT PRIMARY KEY,
    user_id INT REFERENCES users(user_id),
    product_id INT REFERENCES products(product_id),
    timestamp TIMESTAMP,
    quantity INT,
    total_price DECIMAL(10,2)
);

-- WISHLISTS
CREATE TABLE wishlists (
    wishlist_id INT PRIMARY KEY,
    user_id INT REFERENCES users(user_id),
    product_id INT REFERENCES products(product_id),
    added_on DATE
);

CREATE INDEX idx_products_price ON products(price);
CREATE INDEX idx_orders_user ON orders(user_id);
CREATE INDEX idx_orders_product ON orders(product_id);
CREATE INDEX idx_wishlist_user ON wishlists(user_id);

-- USERS
COPY users(user_id, name, email, registration_date, region)
FROM 'C:/pg_imports/dataset_medium/users.csv'
CSV HEADER;

-- CATEGORIES
COPY categories(category_id, name, description)
FROM 'C:/pg_imports/dataset_medium/categories.csv'
CSV HEADER;

-- PRODUCTS
COPY products(product_id, name, price, brand, rating, category_id)
FROM 'C:/pg_imports/dataset_medium/products.csv'
CSV HEADER;

-- ORDERS
COPY orders(order_id, user_id, product_id, timestamp, quantity, total_price)
FROM 'C:/pg_imports/dataset_medium/orders.csv'
CSV HEADER;

-- WISHLISTS
COPY wishlists(wishlist_id, user_id, product_id, added_on)
FROM 'C:/pg_imports/dataset_medium/wishlists.csv'
CSV HEADER;

-- Q1 — Category + Price Recommendation (Content-based)
EXPLAIN ANALYZE SELECT DISTINCT rec.product_id, rec.name, rec.price, rec.rating
FROM orders o
JOIN products p1 ON o.product_id = p1.product_id
JOIN products rec ON rec.category_id = p1.category_id
WHERE o.user_id = 1
  AND rec.product_id <> p1.product_id
  AND rec.price BETWEEN p1.price * 0.7 AND p1.price * 1.3
ORDER BY rec.rating DESC
LIMIT 10;

-- Q2 — Collaborative Filtering (Users who bought same product)
EXPLAIN ANALYZE SELECT rec.product_id, rec.name, COUNT(*) AS popularity
FROM orders o1
JOIN orders o2 ON o1.product_id = o2.product_id
JOIN orders o3 ON o2.user_id = o3.user_id
JOIN products rec ON rec.product_id = o3.product_id
WHERE o1.user_id = 1
  AND o2.user_id <> 1
  AND rec.product_id NOT IN (
      SELECT product_id FROM orders WHERE user_id = 1
  )
GROUP BY rec.product_id, rec.name
ORDER BY popularity DESC
LIMIT 5;

-- Q3 — Region-Based Popular Products
EXPLAIN ANALYZE SELECT o.product_id, COUNT(*) AS total_orders
FROM orders o
JOIN users u ON u.user_id = o.user_id
WHERE u.region = 'EU'
GROUP BY o.product_id
ORDER BY total_orders DESC
LIMIT 10;

-- Q4 — Wishlist-Based Recommendation
EXPLAIN ANALYZE SELECT p.product_id, p.name, p.price
FROM wishlists w
JOIN products p ON p.product_id = w.product_id
WHERE w.user_id = 1;

-- Q5 — Hybrid Recommendation (Weighted)
EXPLAIN ANALYZE WITH purchase_score AS (
    SELECT rec.product_id, COUNT(*) * 2 AS score
    FROM orders o
    JOIN products p1 ON o.product_id = p1.product_id
    JOIN products rec ON rec.category_id = p1.category_id
    WHERE o.user_id = 1 AND rec.product_id <> p1.product_id
    GROUP BY rec.product_id
),
wishlist_score AS (
    SELECT rec.product_id, COUNT(*) * 1.5 AS score
    FROM wishlists w
    JOIN products p1 ON w.product_id = p1.product_id
    JOIN products rec ON rec.category_id = p1.category_id
    WHERE w.user_id = 1 AND rec.product_id <> p1.product_id
    GROUP BY rec.product_id
),
collab_score AS (
    SELECT rec.product_id, COUNT(*) AS score
    FROM orders o1
    JOIN orders o2 ON o1.product_id = o2.product_id
    JOIN orders o3 ON o2.user_id = o3.user_id
    JOIN products rec ON rec.product_id = o3.product_id
    WHERE o1.user_id = 1
      AND rec.product_id NOT IN (
          SELECT product_id FROM orders WHERE user_id = 1
      )
    GROUP BY rec.product_id
)
SELECT p.product_id, p.name,
       COALESCE(pu.score,0) +
       COALESCE(wi.score,0) +
       COALESCE(co.score,0) AS total_score
FROM products p
LEFT JOIN purchase_score pu ON p.product_id = pu.product_id
LEFT JOIN wishlist_score wi ON p.product_id = wi.product_id
LEFT JOIN collab_score co ON p.product_id = co.product_id
ORDER BY total_score DESC
LIMIT 5;