"""Creates ops.db, a synthetic stand-in for the order, invoice and CRM systems."""
import pathlib
import sqlite3

DB = pathlib.Path(__file__).with_name("ops.db")

SQL = """
CREATE TABLE customers(customer_id TEXT PRIMARY KEY, name TEXT, phone TEXT, email TEXT, tier TEXT, city TEXT);
CREATE TABLE orders(order_id TEXT PRIMARY KEY, customer_id TEXT, status TEXT, total_egp REAL, placed_on TEXT, eta TEXT);
CREATE TABLE invoices(invoice_id TEXT PRIMARY KEY, order_id TEXT, amount_egp REAL, status TEXT, due_on TEXT);
INSERT INTO customers VALUES
 ('CUS-501','Test Customer A','01000000001','a@example.com','Gold','Cairo'),
 ('CUS-502','Test Customer B','01100000002','b@example.com','Standard','Alexandria');
INSERT INTO orders VALUES
 ('ORD-1001','CUS-501','Shipped',2450,'2026-12-15','2026-12-24'),
 ('ORD-1002','CUS-502','Processing',780,'2026-12-20','2026-12-27'),
 ('ORD-1003','CUS-501','Delivered',1290,'2026-12-02','2026-12-06');
INSERT INTO invoices VALUES
 ('INV-9001','ORD-1001',2450,'Paid','2026-12-15'),
 ('INV-9002','ORD-1002',780,'Unpaid','2027-01-04'),
 ('INV-9003','ORD-1003',1290,'Paid','2026-12-02');
"""


def build():
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SQL)
    con.close()


if __name__ == "__main__":
    build()
    print("Created", DB)
