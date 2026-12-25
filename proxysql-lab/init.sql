CREATE ROLE lab_writer LOGIN PASSWORD 'lab_backend_only';
CREATE TABLE public.demo (id int PRIMARY KEY, label text);
INSERT INTO demo SELECT n, 'item-' || n FROM generate_series(1,200) n;
GRANT SELECT, DELETE ON demo TO lab_writer;
CREATE FUNCTION check_delete_size() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (SELECT count(*) FROM removed) > 100 THEN
   RAISE EXCEPTION 'LAB_DB_LIMIT: maximum 100 rows per DELETE';
 END IF;
 RETURN NULL;
END $$;
CREATE TRIGGER guard_delete AFTER DELETE ON demo
REFERENCING OLD TABLE AS removed FOR EACH STATEMENT EXECUTE FUNCTION check_delete_size();

