CREATE TABLE IF NOT EXISTS accounts(
 id int PRIMARY KEY, name text NOT NULL, balance bigint NOT NULL CHECK(balance>=0),
 typical bigint NOT NULL CHECK(typical>0), city text NOT NULL
)@@
INSERT INTO accounts VALUES
 (1,'Mohamed H.',12000000,20000,'Agadir'),(2,'Salma B.',8000000,90000,'Rabat'),
 (3,'Yassine A.',21000000,150000,'Casa'),(4,'Lina M.',9000000,40000,'Tanger')
 ON CONFLICT DO NOTHING@@
CREATE TABLE IF NOT EXISTS merchants(id int PRIMARY KEY,name text NOT NULL, prior_cases int NOT NULL)@@
INSERT INTO merchants VALUES (1,'Atlas Café',0),(2,'Pixel Store',0),(3,'Nova Market',4),
 (4,'Marina Voyages',0),(5,'GAB Centre',0) ON CONFLICT DO NOTHING@@
CREATE TABLE IF NOT EXISTS operations(
 id uuid PRIMARY KEY, source int NOT NULL REFERENCES accounts, target int REFERENCES accounts,
 merchant int REFERENCES merchants, amount bigint NOT NULL CHECK(amount>0), channel text NOT NULL,
 authenticated boolean NOT NULL, new_device boolean NOT NULL,
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 status text NOT NULL CHECK(status IN ('APPROVED','REVIEW','DECLINED')),
 score int CHECK(score BETWEEN 0 AND 100), reasons text NOT NULL, features jsonb NOT NULL,
 model text NOT NULL, label boolean, note text, resolved timestamptz,
 CHECK ((target IS NULL) <> (merchant IS NULL)), CHECK(target <> source)
)@@
CREATE INDEX IF NOT EXISTS recent ON operations(source,created DESC)@@
CREATE INDEX IF NOT EXISTS bymerchant ON operations(merchant,label)@@
CREATE TABLE IF NOT EXISTS ledger(
 operation uuid REFERENCES operations, account int REFERENCES accounts,
 delta bigint NOT NULL, PRIMARY KEY(operation,account)
)@@
CREATE TABLE IF NOT EXISTS events(
 seq bigserial PRIMARY KEY, operation uuid REFERENCES operations,
 payload jsonb NOT NULL, sent boolean DEFAULT false
)@@
CREATE OR REPLACE FUNCTION emit_event() RETURNS trigger LANGUAGE plpgsql AS '
BEGIN
 INSERT INTO events(operation,payload) VALUES(NEW.id,to_jsonb(NEW));
 RETURN NEW;
END;'@@
CREATE OR REPLACE TRIGGER changes AFTER INSERT OR UPDATE ON operations
FOR EACH ROW EXECUTE FUNCTION emit_event()@@
