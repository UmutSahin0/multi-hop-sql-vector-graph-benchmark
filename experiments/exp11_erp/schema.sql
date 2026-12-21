PRAGMA foreign_keys=ON;
CREATE TABLE customers(account TEXT PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL);
CREATE TABLE agreements(ref TEXT PRIMARY KEY, valid_from TEXT, valid_to TEXT, pdf BLOB NOT NULL);
CREATE TABLE suppliers(vendor TEXT PRIMARY KEY, name TEXT UNIQUE, dispatch_site TEXT, agreement TEXT REFERENCES agreements);
CREATE TABLE supplier_audits(ref TEXT PRIMARY KEY, vendor TEXT REFERENCES suppliers, issued TEXT, pdf BLOB NOT NULL);
CREATE TABLE purchase_orders(po TEXT PRIMARY KEY, vendor TEXT REFERENCES suppliers, placed TEXT, item TEXT, cents_per_kg INTEGER CHECK(cents_per_kg>0));
CREATE TABLE receipts(receipt TEXT PRIMARY KEY, po TEXT REFERENCES purchase_orders, received TEXT, mill_heat TEXT, kg INTEGER CHECK(kg>0), inspection TEXT);
CREATE TABLE work_orders(lot TEXT PRIMARY KEY, operation TEXT, closed TEXT, line TEXT, shift_log TEXT);
-- Each posting books a weight against one incoming reel, either bought or made in house.
CREATE TABLE material_issues(
  lot TEXT REFERENCES work_orders, feeder TEXT NOT NULL, kg INTEGER CHECK(kg>0),
  source_lot TEXT REFERENCES work_orders, receipt TEXT REFERENCES receipts,
  CHECK ((source_lot IS NULL) <> (receipt IS NULL)), CHECK (source_lot <> lot),
  PRIMARY KEY(lot,feeder)
);
CREATE TABLE sales_orders(so TEXT PRIMARY KEY, account TEXT REFERENCES customers, ordered TEXT, product TEXT);
CREATE TABLE deliveries(dispatch TEXT PRIMARY KEY, so TEXT REFERENCES sales_orders, lot TEXT REFERENCES work_orders, shipped TEXT, carrier TEXT, tracking TEXT);
CREATE TABLE invoices(invoice TEXT PRIMARY KEY, so TEXT REFERENCES sales_orders, billed TEXT, net_cents INTEGER);
CREATE TABLE tickets(ticket TEXT PRIMARY KEY, account TEXT REFERENCES customers, opened TEXT, complaint TEXT);
CREATE TABLE field_visits(visit TEXT PRIMARY KEY, ticket TEXT REFERENCES tickets, dispatch TEXT REFERENCES deliveries, attended TEXT, engineer TEXT, report TEXT);
CREATE TABLE correspondence(message TEXT PRIMARY KEY, ticket TEXT REFERENCES tickets, sent TEXT, sender TEXT, body TEXT);
